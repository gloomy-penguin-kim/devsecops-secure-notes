# Title

### Test for CloudWatch login errors

From postman, a failing login:

![Failed Login](../../images/runtime-detection/failed-login-postman.png)

To see the logs in CloudWatch:

```shell
aws lightsail get-container-log `
  --service-name securenotes-api `
  --container-name securenotes `
  --filter-pattern "auth.login_failed" `
  --region us-east-1 --profile securenotes-admin
```

From the CloudWatch logs: 

![Failed Login](../../images/runtime-detection/failed-login-cloudwatch-log.png)

Set up an alert for realtime monitoring that emails 

```shell
aws logs create-log-group --log-group-name "/lightsail/securenotes" --region us-east-1 --profile securenotes-admin
aws logs put-retention-policy --log-group-name "/lightsail/securenotes" --retention-in-days 14 --region us-east-1 --profile securenotes-admin

aws logs put-metric-filter `
  --log-group-name "/lightsail/securenotes" `
  --filter-name "SecureNotesProdFailedLogins" `
  --filter-pattern '{ $.event = \"auth.login_failed\" }' `
  --metric-transformations "metricName=ProdFailedLogins,metricNamespace=SecureNotes/Security,metricValue=1" `
  --region us-east-1 --profile securenotes-admin

$TOPIC = aws sns create-topic --name securenotes-security-alerts --query TopicArn --output text --region us-east-1 --profile securenotes-admin
aws sns subscribe --topic-arn $TOPIC --protocol email --notification-endpoint "gloomy.penguin.kim@gmail.com" --region us-east-1 --profile securenotes-admin
```

A good response: 

```json
{                                                                                                                                                                                                                       
    "SubscriptionArn": "pending confirmation"
}
```

Check the pending alarmfor the ARN: 

```shell
aws sns list-subscriptions-by-topic --topic-arn $TOPIC --query "Subscriptions[].SubscriptionArn" --region us-east-1 --profile securenotes-admin
```

Get a copy of the trust policy from AWS for teh github-actions-deploy role already used:

```shell
aws iam get-role --role-name github-actions-deploy --query Role.AssumeRolePolicyDocument --profile securenotes-admin |
  Set-Content -Encoding ascii infrastructure\aws\log-forwarder-trust.json
```

Get the Lightsail service ARN:

```shell
aws lightsail get-container-services --service-name securenotes-api --query "containerServices[0].arn" --output text --region us-east-1 --profile securenotes-admin
```

Create a file at `infrastructure\aws\log-forwarder-policy.json` with the ARN:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ReadLightsailContainerLogs",
      "Effect": "Allow",
      "Action": "lightsail:GetContainerLog",
      "Resource": "<ARN>"
    },
    {
      "Sid": "WriteForwardedLogs",
      "Effect": "Allow",
      "Action": ["logs:CreateLogStream", "logs:PutLogEvents"],
      "Resource": "arn:aws:logs:us-east-1:973750561741:log-group:/lightsail/securenotes:log-stream:*"
    }
  ]
}
```

Create the role and attach the policy:

```yaml
aws iam create-role `
  --role-name github-actions-log-forwarder `
  --assume-role-policy-document file://infrastructure/aws/log-forwarder-trust.json `
  --description "Scheduled GitHub Actions job: copy Lightsail container logs to CloudWatch" `
  --profile securenotes-admin

aws iam put-role-policy `
  --role-name github-actions-log-forwarder `
  --policy-name forward-lightsail-logs `
  --policy-document file://infrastructure/aws/log-forwarder-policy.json `
  --profile securenotes-admin
```

Verify that it was created correctly:

```shell
aws iam list-role-policies --role-name github-actions-log-forwarder --profile securenotes-admin
```

Response:  

```shell
{               
    "PolicyNames": [                                                                   
        "forward-lightsail-logs"                                                                
    ]                           
}
```

Create the document to forward Lightsail Logs to CloudWatch: `log-forward.yml`

How it works:

-Schedule: it runs at :07, :22, :37 and :52 past each hour, staying off the top of the hour, when GitHub's schedules are most delayed.
-Windows: each run copies completed 15-minute windows, waiting 5 minutes after a window closes so Lightsail's logs have arrived. It re-checks the last hour, so a skipped run is caught up by the next one.
-No double counting: a window's log stream in CloudWatch is named after its start time, like window-20261213T0730Z. If that stream already exists, an earlier run handled the window and it's skipped. A window with no events never gets a stream.
-The page token was a trap. The step-0 output returned a nextPageToken even with a single event, so a naive "loop until there's no token" would never stop. The script stops on an empty page, a repeated token, or after 50 pages.
-Nothing private in public logs. The repo is public, so anyone can read its Actions logs. The script prints only counts and window names, never log contents, and the run summary shows a table of windows and counts.