### 01: Error - Python App Event Logging and Trivy Report Upload
First, we have the smoke test section (a test deployment with an in memory database that demonstrates the container can serve HTTP requests under hardened conditions) of my build missing its new security_events.py file and we also have found that Trivy will fail if there is not a report for it to upload as action/upload-artifact.  

![Python App Event Logging and Trivy Report Upload Errors](images/01_python_event_logging_and_trivy.png)

The Event Logging issue was fixed by modifying the Dockerfile so that security_events.py was included.

![Dockerfile Resolution](images/01_docker_resolution.png)

Next, Trivy's setting for `if-no-files-found` was modified from `error` to be `warning`.

![Trivy Settings](images/01_trivy_resolution.png)

And here we have it all green and good: 

![Green and Good](images/01_working_again.png)

--- 

### 02: Modification - Trivy Summary

I found out that you can useu GitHub's built-in `$GITHUB_STEP_SUMMARY` Markdown output plus Trivy's JSON vulnerability fields to create a lovely output summary. 

![Trivy Summary Code](images/02_trivy_github_summary.png)

The report:

![Trivy Output Summary](images/02_trivy_output_summary.png)