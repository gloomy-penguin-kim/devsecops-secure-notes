# OWASP ZAP: Dynamic Application Security Testing (DAST) and API Security

## 1. Objectives and Scope

This walkthrough evaluates the security of the SecureNotes REST API through dynamic application security testing (DAST), authentication and authorization tests, and automated regression testing. It documents the test environment, evidence collected, findings, remediation, and remaining limitations. OWASP Juice Shop was used in the course's introductory exercises; SecureNotes is the application assessed in this report.

DAST exercises a running application and examines its responses. By contrast, static application security testing (SAST) analyzes source code and configuration without executing the application, while software composition analysis (SCA) assesses third-party components for known vulnerabilities. These approaches complement one another but do not establish that an application is vulnerability-free.

## 2. Testing Environment

### 2.1 Docker and Networking

```powershell
# Create an isolated Docker network
docker network create securenotes-dast-net

# Build the application
docker build -t securenotes:dast .

# Start the application with a disposable database
docker run -d `
  --name securenotes-dast `
  --network securenotes-dast-net `
  --read-only `
  --cap-drop=ALL `
  --tmpfs /tmp `
  -e APP_ENV=development `
  -e DATABASE_URL=sqlite:////tmp/securenotes-dast.db `
  -e "JWT_SECRET_KEY=$([guid]::NewGuid())" `
  -p 127.0.0.1:5000:5000 `
  securenotes:dast
```

Initialize the disposable database:

```powershell
docker exec securenotes-dast `
  flask --app "app:create_app()" init-db
```

Verify that the application responds:

```powershell
Invoke-RestMethod http://127.0.0.1:5000/health
```

Inspect the current response headers:

```powershell
Invoke-WebRequest http://127.0.0.1:5000/health -UseBasicParsing |
    Select-Object -ExpandProperty Headers
```

The initial response headers are shown below:

![Initial response headers](images/owasp-zap/first-run-headers-before.png)


### 2.2 OWASP ZAP

Pull the OWASP ZAP container image before scanning: `docker pull zaproxy/zap-stable`.


## 3. OWASP ZAP API Security Scan

### 3.1 Scan Configuration

An OpenAPI specification was created at `dast/openapi.yaml` to describe the SecureNotes endpoints, request bodies, and expected responses.

![OpenAPI.yml](images/owasp-zap/openapi.yml.png)

#### **3.1.1 Specification objective**

The SecureNotes OpenAPI specification provides a machine-readable description of the REST API, including available operations, request schemas, authentication requirements, and expected responses.

The specification serves as an API contract and provides structured input for automated dynamic application security testing.

**Source:** `dast/openapi.yaml`

```
openapi: 3.0.3

info:
  title: SecureNotes API
  version: 1.0.0
  description: API security testing in an isolated Docker environment.

servers:
  - url: http://securenotes-dast:5000
    description: Isolated DAST testing environment
```

The server definition intentionally targets the disposable testing environment rather than the production Lightsail endpoint.

#### **3.1.2 Specification architecture**

<img src="../images/dast-execution-architecture.png" alt="Dast Execution Architecture" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px">  


| Specification component | Responsibility                       |
| ----------------------- | ------------------------------------ |
| `info`                  | API identification and version       |
| `servers`               | Target execution environment         |
| `tags`                  | Logical operation grouping           |
| `paths`                 | Endpoint and HTTP method definitions |
| `operationId`           | Unique operation identification      |
| `requestBody`           | Expected request structure           |
| `responses`             | Expected response behavior           |
| `securitySchemes`       | Authentication mechanism             |
| `schemas`               | Reusable data definitions            |
| `parameters`            | Reusable request parameters          |

#### **3.1.3 API operation inventory**

The current specification defines eight operations across six endpoint paths.

| Operation ID   | Method | Endpoint           | JWT required |
| -------------- | ------ | ------------------ | ------------ |
| `healthCheck`  | GET    | `/health`          | No           |
| `registerUser` | POST   | `/register`        | No           |
| `loginUser`    | POST   | `/login`           | No           |
| `getNotes`     | GET    | `/notes`           | Yes          |
| `createNote`   | POST   | `/notes`           | Yes          |
| `updateNote`   | PUT    | `/notes/{note_id}` | Yes          |
| `deleteNote`   | DELETE | `/notes/{note_id}` | Yes          |
| `logoutUser`   | DELETE | `/logout`          | Yes          |


#### **3.1.4 Reusable request and response schemas**

The specification defines six reusable schemas.

| Schema                | Purpose                               |
| --------------------- | ------------------------------------- |
| `RegistrationRequest` | New account registration              |
| `LoginRequest`        | User authentication                   |
| `TokenResponse`       | JWT access token response             |
| `NoteRequest`         | Note creation and modification        |
| `Note`                | Serialized note representation        |
| `ErrorResponse`       | Structured application error response |

Reusable schemas reduce duplication and improve consistency between related operations.

For example, note creation and modification both reference the same request schema.

```yaml
requestBody:
  required: true
  content:
    application/json:
      schema:
        $ref: "#/components/schemas/NoteRequest"
```

The referenced schema establishes the expected note content requirements.

```yaml
NoteRequest:
  type: object
  required: [content]
  properties:
    content:
      type: string
      minLength: 1
      maxLength: 5000
      description: Note content must satisfy length requirements after trimming whitespace.
      example: Disposable DAST test note
```

#### **3.1.5 Input validation requirements**

| Input                 | Minimum       | Maximum          | Additional requirement          |
| --------------------- | ------------- | ---------------- | ------------------------------- |
| Registration username | 3 characters  | 80 characters    | Length evaluated after trimming |
| Registration password | 12 characters | 128 characters   | Required string                 |
| Note content          | 1 character   | 5,000 characters | Length evaluated after trimming |
| Note identifier       | 1             | Not specified    | Integer path parameter          |

These constraints provide a foundation for generating boundary-value security tests.

For example:

| Test input                              | Expected behavior                          |
| --------------------------------------- | ------------------------------------------ |
| Two-character registration username     | Reject                                     |
| Three-character registration username   | Accept if other requirements are satisfied |
| Eleven-character registration password  | Reject                                     |
| Twelve-character registration password  | Accept if other requirements are satisfied |
| Empty note content                      | Reject                                     |
| Whitespace-only note content            | Reject                                     |
| Note content exceeding 5,000 characters | Reject                                     |

These are expected application behaviors derived from the documented requirements. They do not represent independently executed test results.

OpenAPI schema declarations describe expected validation behavior. Flask must independently enforce those requirements during application execution.

#### **3.1.6 JWT authentication declaration**

The specification defines a reusable HTTP bearer authentication scheme.

```yaml
securitySchemes:
  bearerAuth:
    type: http
    scheme: bearer
    bearerFormat: JWT
    description: JWT access token obtained through POST /login.
```

Protected operations reference this scheme:

```yaml
security:
  - bearerAuth: []
```

The corresponding HTTP authentication header is:

```yaml
Authorization: Bearer <access_token>
```

The intended authentication sequence is:
<img src="../images/3.1.6-jwt-authentication-declaration.png" alt="JWT Authentication" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px">  

The OpenAPI declaration identifies the authentication mechanism but does not itself establish an authenticated ZAP session.

Authentication acquisition, token extraction, session maintenance, and token revocation testing require additional testing configuration or targeted regression tests.

#### **3.1.7 Reusable security responses**

The specification defines five reusable response components.

| Response component  | HTTP status | Security significance                             |
| ------------------- | ----------- | ------------------------------------------------- |
| `InvalidInput`      | 400         | Invalid JSON or input validation failure          |
| `Unauthorized`      | 401         | Missing, expired, or revoked authentication token |
| `InvalidToken`      | 422         | Invalid JWT                                       |
| `NoteNotFound`      | 404         | Missing or unauthorized note                      |
| `RateLimitExceeded` | 429         | Request rate enforcement                          |

The `Unauthorized` response includes examples distinguishing different JWT failure conditions.

| Condition   | Error identifier          |
| ----------- | ------------------------- |
| Missing JWT | `authentication_required` |
| Expired JWT | `token_expired`           |
| Revoked JWT | `token_revoked`           |

This supports consistent error handling and explicit security regression assertions.

Returning HTTP 404 for unauthorized note access also avoids explicitly confirming whether another user's requested note exists.

#### **3.1.8 Specification-driven assessment limitations**

| Limitation                        | Implication                                                        |
| --------------------------------- | ------------------------------------------------------------------ |
| Manually maintained specification | API implementation and documentation may diverge                   |
| Authentication declaration only   | Does not automatically authenticate ZAP                            |
| Documented input constraints      | Does not guarantee server-side validation                          |
| Documented response schemas       | Does not guarantee actual response conformance                     |
| No automated route comparison     | Undocumented operations may be omitted from assessment             |
| No explicit coverage measurement  | Specification import does not guarantee complete operation testing |
| Ownership requirements            | Require additional cross-user authorization tests                  |

The OpenAPI specification supports security testing by describing the intended application interface. It is not independently a security enforcement mechanism.

### 3.2 Scan Execution

Run the initial local API scan:

```powershell
docker run --rm -t `
  --network securenotes-dast-net `
  -v "${PWD}/dast:/zap/wrk/:rw" `
  zaproxy/zap-stable `
  zap-api-scan.py `
  -t /zap/wrk/openapi.yaml `
  -f openapi `
  -r zap-report.html `
  -J zap-report.json `
  -I
```

### 3.3 Scan Results and Summary

ZAP imported the OpenAPI definition, identified the documented endpoints, performed API security testing, and generated HTML and JSON reports. The `-I` option prevents warnings alone from failing this exploratory run. The first scan was unauthenticated; rate limiting may also have restricted the depth of testing on some endpoints.

![OWASP ZAP Local Run](images/owasp-zap/owasp-zap-local-run.png)

#### Initial Scan Warnings

![OWASP ZAP Local Run Warnings](images/owasp-zap/owasp-zap-local-run_warnings.png)

| Warning | Interpretation | Planned response |
| --- | --- | --- |
| Unexpected Content-Type (21 instances) | Some responses did not match the content type described in the OpenAPI specification. | Examine Flask's error responses and their `Content-Type` headers. |
| Missing X-Content-Type-Options | The response did not explicitly disable MIME sniffing. | Add `X-Content-Type-Options: nosniff`. |

A separate review of response headers also led to adding `Cross-Origin-Resource-Policy: same-origin`. That header change is a hardening measure; it is not listed as an alert in the saved initial ZAP JSON report.

The application changes and follow-up testing are documented in Section 6.

### 3.4 Authenticated DAST

Create a disposable test account:

```powershell
$base = "http://127.0.0.1:5000"

$username = "zap_$([guid]::NewGuid().ToString('N').Substring(0,8))"
$password = "Test!$([guid]::NewGuid().ToString('N'))"

$body = @{
    username = $username
    password = $password
} | ConvertTo-Json

Invoke-RestMethod `
    -Method Post `
    -Uri "$base/register" `
    -ContentType "application/json" `
    -Body $body
```

Log in and obtain a JWT:

```powershell
$login = Invoke-RestMethod `
    -Method Post `
    -Uri "$base/login" `
    -ContentType "application/json" `
    -Body $body

$jwt = $login.access_token
```

Use the token to test a protected endpoint:

```powershell
$headers = @{
    Authorization = "Bearer $jwt"
}

Invoke-WebRequest `
    -Uri "$base/notes" `
    -Headers $headers `
    -UseBasicParsing |
    Select-Object StatusCode, Content
```

![Authenticated test setup](images/owasp-zap/authenticated-test-setup.png)


Run OWASP ZAP with the JWT:

```powershell
docker run --rm -t `
  --network securenotes-dast-net `
  -v "${PWD}/dast:/zap/wrk/:rw" `
  -e "ZAP_AUTH_HEADER_VALUE=Bearer $jwt" `
  -e ZAP_AUTH_HEADER_SITE=securenotes-dast `
  zaproxy/zap-stable `
  zap-api-scan.py `
  -t /zap/wrk/openapi.yaml `
  -f openapi `
  -r zap-auth-report-auth.html `
  -J zap-auth-report-auth.json `
  -I
```

The authenticated scan output is shown below:

![Authenticated Test with Zap](images/owasp-zap/authenticated-test-zap.png)

The resulting HTML report is shown below:

![Authenticated ZAP API scan HTML report](images/owasp-zap/authenticated-test-zap-html%20.png)


Saved reports:

| Assessment | HTML | JSON |
|--|--|--|
|OWASP ZAP Report Auth|[html](../../dast/zap-report-auth.html)|[json](../../dast/zap-report-auth.json)


## 4. CI/CD Pipeline Integration

### 4.1 GitHub Actions DAST Workflow

DAST was originally ran separately but is now considered a vital step in the `security.yml` workflow.  The DAST job is dependent on the successfulful run of a job called container-check, which is responsible for building an image of the SecureNotes repository code to run a smoketest and Trivy.  As a result, these jobs have already ran as a requirement to container-check: pytest, semgrep, sca (SBOM), and iac-policy (Checkov and OPA).  DAST is the final scan ran before the 6 test security gate is finished. It will be called everytime the `security-gate` job is listed: for main branch protection and as defined at the top of `.github/workflows/security.yml`

![Security.yml workflow](images/owasp-zap/github-workflow-security.yml.png)

#### Integrations with Branch Protection

The dast job depends on the successful completion of the container-security checks. The final security-gate job evaluates the results of all required security validation jobs, including DAST.

The protected main branch requires a successful security-gate check before a pull request can be merged. Therefore, a HIGH-risk ZAP finding prevents the DAST job from succeeding and causes the overall security gate to fail.

This implements a fail-closed policy for HIGH-risk DAST findings while allowing lower-severity observations to be recorded and evaluated separately.

### 4.2 Automated ZAP Execution

DAST is integrated into the SecureNotes CI/CD pipeline through the `.github/workflows/security.yml` GitHub Actions workflow.

![GitHub Workflow DAST Job](images/owasp-zap/gtihub-worfklow-dast.png)

The automated process:

- Checks out the SecureNotes source code and builds the Docker image.

- Starts the application in an isolated Docker network using a temporary SQLite database and generated JWT signing secret.

- Initializes the database and checks the /health endpoint to verify application availability.

- Executes an OWASP ZAP OpenAPI-driven passive assessment against http://securenotes-dast:5000.
  - Currently, the `I` flag allow ZAP to ignore warnings and does not report them as errors 
  - Uses custom configurations and settings by importing `dast/openapi.yaml`  

- Generates an HTML and JSON security assessment report.

- Uses `zap-report.json` to filter out HIGH Severity messages to determine if this job completes successfully

- Uploads the two reports as a GitHub Actions artifacts.  They are kept in GitHub for 14 days.

The GitHub Actions workflow uses `zap-api-scan.py` for passive analysis; it does not reproduce the locally executed `zap-api-scan.py` active API tests. The `dast` job is configured as a required check for merges into `main`. JWT-authenticated API scanning was performed separately in the local testing environment.

### 4.3 Report Generation and Artifact Retention

ZAP generates HTML and JSON reports describing identified alerts, affected endpoints, risk classifications, and recommended remediation measures.

The GitHub workflow generates `zap-report.html` and `zap-report.json`.  It uploads these as artifacts using the GitHub supplied Action `actions/upload-artifact` when the workflow completes along with theh SBOM report and Trivy Vulnerability report.

The artifact-upload step uses `if: always()` so GitHub attempts to save the report even when an earlier step fails. The configured retention period is 14 days, and a missing report generates an error.

See documents located under `dast/`:
|Time|HTML|JSON|
|--|--|--|
|OWASP ZAP Report Before|[html](../../dast/zap-report-before.html)|[json](../../dast/zap-report-before.json)
|OWASP ZAP Report After|[html](../../dast/zap-report-after.html)|[json](../../dast/zap-report-after.json)
|OWASP ZAP Report Auth|[html](../../dast/zap-report-auth.html)|[json](../../dast/zap-report-auth.json)

![ZAP HTML report uploaded as a GitHub Actions artifact](images/owasp-zap/github-artifact-zap-report.png)

The generated ZAP HTML files are excluded from Semgrep through `.semgrepignore`. This avoids false alarms caused by scanning test-report content as though it were maintained application source code.

### 4.4 Security Gates and Exit Codes

The SecureNotes CI/CD pipeline uses OWASP ZAP to perform automated dynamic security testing against a running instance of the application. A severity-based security gate was designed to prevent pull requests containing HIGH-risk findings from being merged into the protected main branch.

The ZAP OpenAPI-driven passive assessment generates both HTML and JSON reports. The -I option prevents warning-level alerts from automatically failing the scan. Instead, a separate enforcement step evaluates the JSON report using jq.

ZAP categorizes alert severity using the riskcode field:

| ZAP alert risk code | Severity      | Custom security gate |
| ------------------- | ------------- | -------------------- |
| 0                   | Informational | Pass                 |
| 1                   | Low           | Pass                 |
| 2                   | Medium        | Pass                 |
| 3                   | High          | Fail                 |


The enforcement step counts findings with a riskcode of 3 or greater. If at least one HIGH-risk finding exists, the step exits with status code 1, causing the dast job to fail. Missing, empty, or structurally invalid reports must also cause validation to fail.

Informational, LOW, and MEDIUM findings remain available for review but do not automatically block a merge under the project's current risk policy.

### 4.5 Limitations  

The current automated DAST workflow uses OpenAPI-driven passive security assessment. Active API testing and authenticated security experiments are performed separately.

Detailed workflow configuration, severity enforcement, artifact retention, and environment cleanup are documented in [Security Validation Workflow](../workflows/01-security.md), Section 4.6.

## 5. Vulnerability Identification and Triage

This section analyzes the alerts recorded in the initial ZAP HTML and JSON reports. Section 6 describes the corresponding application changes and follow-up tests.

### 5.1 Findings by Severity

![Initial ZAP HTML report overview](images/owasp-zap/regular-test-zap-html%20.png)

The HTML report summarizes the API scan, including alert classifications and request statistics. These statistics provide context for interpreting the alerts but are not themselves vulnerabilities.

![ZAP HTML report statistics and insights](images/owasp-zap/regular-test-zap-html-insights.png)

The saved initial JSON report contains two low-risk alert categories and two informational categories. The low-risk findings were unexpected response content types (21 instances) and a missing `X-Content-Type-Options` header (one instance). The informational alerts identify client-error responses and an authentication request; they do not independently establish exploitable vulnerabilities.

![ZAP HTML report alert summary](images/owasp-zap/regular-test-zap-html-alerts.png)

### 5.2 Medium-Severity Findings

No medium-severity findings were recorded in the saved initial report.

### 5.3 Low-Severity Findings

**Unexpected Content-Type.** ZAP reported 21 instances in which the response content type differed from what the OpenAPI specification expected. Some error responses were returned as HTML rather than JSON. This required checking the application’s error handlers and response formatting.

![ZAP report: unexpected Content-Type finding](images/owasp-zap/regular-test-zap-html-issue1%20.png)

**Missing X-Content-Type-Options.** The initial response did not specify `X-Content-Type-Options: nosniff`. This header instructs browsers not to infer a response’s content type by inspecting its bytes. The report also provides a suggested remediation.

![ZAP report: missing X-Content-Type-Options](images/owasp-zap/regular-test-zap-html-issue2.png)

![ZAP report: recommendation for the missing header](images/owasp-zap/regular-test-zap-html-issue2-resolution.png)

### 5.4 Informational Findings

The report also recorded client-error responses and the identification of an authentication request. These observations were retained as scan evidence. A client-error status alone does not demonstrate a security flaw, particularly when deliberately invalid or unauthorized requests are being tested.  Caching responses will eb considered in the future of SecureNotes.  

![ZAP report: informational alert 1](images/owasp-zap/regular-test-zap-html-inifo1.png)

![ZAP report: informational alert 2](images/owasp-zap/regular-test-zap-html-inifo2.png)

![Zap report: informational alert 3](images/owasp-zap/zap-report-info.png)

### 5.5 False Positives and Accepted Risks

The available reports do not document a confirmed false positive or formal acceptance of a specific vulnerability. Informational findings were retained for context, while response-header and error-format issues were selected for remediation. Future risk acceptance should document the rationale, affected endpoints, and compensating controls.

## 6. Remediation and Re-testing

The findings in Section 5 prompted changes to response headers and JSON error handling. This section describes the changes, rebuilding the disposable test container, and verifying the updated application.

### 6.1 Remediation Objectives

The following responses and headers were targeted during remediation:

| Header or response type | Desired value or behavior |
| --- | --- |
| `X-Content-Type-Options` | `nosniff` |
| `Cross-Origin-Resource-Policy` | `same-origin` |
| JSON API error responses | `Content-Type: application/json` |

`Cross-Origin-Resource-Policy` was added as a separate hardening measure during response-header review; the initial saved ZAP JSON does not list its absence as an alert.

### 6.2 Application Changes

#### Security Response Headers

An `after_request` handler was added to set the security headers consistently on API responses. `nosniff` discourages browser MIME sniffing, while `same-origin` restricts cross-origin resource use where appropriate for the application’s intended clients.

```python
  @app.after_request
  def add_security_headers(response):
      response.headers["X-Content-Type-Options"] = "nosniff"
      response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
      return response
```

#### JSON Error Responses

Flask error handlers were updated so selected errors, including `404 Not Found`, `405 Method Not Allowed`, and `429 Too Many Requests`, return a JSON body with an `application/json` content type. This makes the error responses more consistent with the API’s OpenAPI specification.

![Flask code returning JSON for error responses](images/owasp-zap/first-run-solution2.png)

### 6.3 Rebuilding and Re-testing

#### Rebuild the Disposable Container

Stop and remove the existing test container before rebuilding the image:

```powershell
docker stop securenotes-dast
docker rm securenotes-dast
```

Build the updated application, start it with a disposable database, and initialize the schema:

```powershell
# Build the application
docker build -t securenotes:dast .

# Start the application with a disposable database
docker run -d `
  --name securenotes-dast `
  --network securenotes-dast-net `
  --read-only `
  --cap-drop=ALL `
  --tmpfs /tmp `
  -e APP_ENV=development `
  -e DATABASE_URL=sqlite:////tmp/securenotes-dast.db `
  -e "JWT_SECRET_KEY=$([guid]::NewGuid())" `
  -p 127.0.0.1:5000:5000 `
  securenotes:dast

# Initialize the database
docker exec securenotes-dast `
  flask --app "app:create_app()" init-db
```

Confirm that the expected response headers are present:

```powershell
Invoke-WebRequest http://127.0.0.1:5000/health -UseBasicParsing |
    Select-Object -ExpandProperty Headers
```

![Updated SecureNotes response headers](images/owasp-zap/new-hearders-for-nosiff-json.png)

#### Run ZAP Again

```powershell
docker run --rm -t `
  --network securenotes-dast-net `
  -v "${PWD}/dast:/zap/wrk/:rw" `
  zaproxy/zap-stable `
  zap-api-scan.py `
  -t /zap/wrk/openapi.yaml `
  -f openapi `
  -r zap-report.html `
  -J zap-report.json `
  -I
```

### 6.4 Verification Results and Evidence

The follow-up local scan was reported as passing without warnings. The saved report labeled *after* contains informational alerts but no low-risk alerts, whereas the report labeled *before* contains the two low-risk categories described in Section 5.

This testing and remediation process supports the NIST Secure Software Development Framework (SSDF) practices related to testing executable code (PW.8) and assessing and responding to vulnerabilities (RV.2).

![Successful local ZAP scan output](images/owasp-zap/owasp-zap-passing.png)

| Assessment | HTML report | JSON report |
| --- | --- | --- |
| Initial scan, labeled “before” | [HTML](../../dast/zap-report-before.html) | [JSON](../../dast/zap-report-before.json) |
| Follow-up scan, labeled “after” | [HTML](../../dast/zap-report-after.html) | [JSON](../../dast/zap-report-after.json) |

| Finding | Initial observation | Application change | Reported follow-up result |
| --- | --- | --- | --- |
| Unexpected Content-Type | 21 instances | Normalized selected HTTP errors to JSON | Not listed among low-risk alerts in the saved “after” report |
| Missing `X-Content-Type-Options` | Header absent | Added `nosniff` | Not listed among low-risk alerts in the saved “after” report |
| Cross-Origin-Resource-Policy review | Missing from inspected responses | Added `same-origin` | Header shown in follow-up response inspection |

> **Evidence check before submission:** The JSON report named `zap-report-after.json` has a generation time earlier than the report named `zap-report-before.json` on December 2, 2026. Verify the scan chronology and report filenames before using the two files as definitive before-and-after evidence.

## 7. SecureNotes API Authorization Testing

Authorization determines whether an authenticated user may access a particular resource. In SecureNotes, an authenticated user may create and manage their own notes, but must not be able to read or change notes belonging to another user. This section examines how the API enforces that boundary and how the behavior was tested.

### 7.1 Establishing User Identity in the Application

SecureNotes is implemented with Flask and uses the `flask_jwt_extended` library for JSON Web Token (JWT) authentication. The application imports `create_access_token`, `jwt_required`, and `get_jwt_identity` for token creation and protected resource access.

![JWT-related imports in app.py](images/owasp-zap/app-py-imports.png)

The `/login` endpoint verifies a username and password, then calls `create_access_token(identity=str(user.id))`. A successful response contains the token in a JSON field named `access_token`. The token includes the user ID as its identity claim and has a configured lifetime of 30 minutes. The user ID is not itself proof of authorization; the server must also verify the token and enforce resource-specific access rules.

![Login handler in app.py](images/owasp-zap/app-py-login.png)

Protected endpoints use `@jwt_required()` to require a valid JWT. After the extension validates the token, `get_jwt_identity()` returns the stored identity. The endpoint can then use that identity to restrict database operations to the authenticated user.

For example, the `GET /notes` handler filters notes by the user ID obtained from the validated token rather than accepting an arbitrary user ID from the client.

![Authenticated user lookup in app.py](images/owasp-zap/app-py-authenticated-usr-query.png)

This distinction is central to the assessment: authentication establishes who made the request, while authorization determines which notes that identity can access.

### 7.2 Identifying API Requests and Object IDs

#### Registering and Logging In

Postman was used to send requests to the SecureNotes API. A request to `POST /register` includes a JSON body with `username` and `password`. When registration succeeds, the API returns the new user's database ID and HTTP `201 Created`; **registration does not issue a JWT**. A separate request to `POST /login` is required to obtain an access token.

The registration request and its response headers are shown below.

![Postman registration response and headers](images/owasp-zap/postman-register-response-headers.png)

For JSON requests, Postman sets `Content-Type: application/json` and normally calculates `Content-Length` automatically. The API does not currently require a separate application API key. An API key for calling applications could be considered in future work, but it would not replace individual user authentication and authorization.

An example request with missing or unsuitable headers is shown below. The precise response depends on the request content and method.

![Postman registration request with missing headers](images/owasp-zap/postman-register-missing-headers.png)

The next example contains incorrect credential field names. This is a request-schema error, not necessarily malformed JSON syntax; the endpoint expects the keys `username` and `password`.

![Postman registration request with incorrect JSON fields](images/owasp-zap/postman-register-invalid-credentials.png)

Sending `PUT /register` also fails because that HTTP method is not implemented for the registration route.

![Postman response to unsupported PUT /register request](images/owasp-zap/postman-register-method-not-allowed.png)

The registration handler uses a SQLAlchemy `User` model to store the new account and returns its ID. In the disposable DAST environment, the configured database is SQLite; the application can use PostgreSQL in other environments.

![User creation logic in app.py](images/owasp-zap/app-py-register-end.png)

Postman also includes general-purpose request headers that are not all application-specific requirements, as shown here:

![Postman generated request headers](images/owasp-zap/postman-create-headers-just.png)

A successful `POST /login` request supplies the registered credentials and returns the `access_token` JWT.

![Successful login and JWT response in Postman](images/owasp-zap/postman-login-successful.png)

Unlike requests to protected endpoints, login does not require an existing bearer token. It does require a correctly structured credential payload.

![Successful login request headers in Postman](images/owasp-zap/postman-login-successsful-headers.png)

#### Creating a Note

To create a note, the client sends `POST /notes` with the JWT in an `Authorization: Bearer <token>` header.

![Authenticated note-creation request headers](images/owasp-zap/postman-create-headers-specific.png)

The JSON request body contains the note's `content` field.

![JSON content submitted when creating a note](images/owasp-zap/postman-create-body-content.png)

After a successful request, the API returns HTTP `201 Created` and JSON containing the new note's ID, content, and creation timestamp.

![JSON response for a newly created note](images/owasp-zap/postman-create-response.png)

In `app.py`, the `POST /notes` handler validates the JSON body, obtains the user ID from the JWT, creates a SQLAlchemy `Note` instance, and commits it to the database. This is how the created note becomes associated with its authenticated owner.

![Note-creation handler in app.py](images/owasp-zap/app-py-notes-post.png)

Tests involving missing or malformed bearer tokens are discussed separately in Section 8 because they primarily concern authentication rather than object-level authorization.

### 7.3 Broken Object Level Authorization (BOLA)

Broken Object Level Authorization (BOLA) occurs when an application permits access to an object without verifying that the requesting identity is authorized to access it. For example, a logged-in user might attempt to modify someone else's note by substituting that note's ID into a request.

SecureNotes exposes `PUT /notes/<int:note_id>` for updating an existing note. The note ID is a **URL path parameter**, not a query parameter. The request also includes the replacement text in a JSON body.

![JSON request body for a note update](images/owasp-zap/postman-update-request-body.png)

The request must include a valid bearer token identifying the logged-in user.

![Authorization header on a note-update request](images/owasp-zap/postman-update-request-headers.png)

When the note belongs to that user, the update succeeds and the endpoint returns the updated note as JSON.

![Successful authorized note update](images/owasp-zap/postman-update-response.png)

To test for BOLA, the same operation was attempted against a note owned by another account. The request used a valid token, but its owner identity did not match the note's owner. SecureNotes rejected the update with `404 Not Found`, so this test demonstrates an **unsuccessful BOLA attempt**, not an exploitable BOLA vulnerability.

![Rejected cross-user note-update request](images/owasp-zap/postman-update-unathorized.png)

The `app.py` update handler enforces ownership in the SQLAlchemy query by filtering on both `id=note_id` and `user_id=int(get_jwt_identity())`. A request for a different user's note therefore returns no matching record. An insecure implementation that filtered only on `note_id` would risk permitting unauthorized changes.

![Ownership-filtered note update in app.py](images/owasp-zap/appy-py-update-note.png)

The `GET /notes` endpoint applies the same ownership principle to reading data. It does not take a note ID or user ID in the URL; it returns only the records associated with the authenticated identity.

![Authorized GET /notes response in Postman](images/owasp-zap/postman-get-note-full.png)

The corresponding code obtains the user ID from `get_jwt_identity()` and applies it in a database query. A different valid JWT identifies a different user and returns that user's notes.

![Ownership-filtered note retrieval in app.py](images/owasp-zap/appy-py-get-notes.png)

A missing bearer token is handled by authentication validation, as shown in Section 8.1. Authorization checks are necessary even when authentication succeeds: a stolen valid token could allow an attacker to act as its owner until the token expires or is revoked.

### 7.4 Automated Authorization Testing

SecureNotes uses pytest to verify application behavior. The test `test_users_cannot_access_each_others_notes` in `tests/test_authorization.py` creates its **own** Flask application and in-memory SQLite database; it does not use the shared `conftest.py` application fixture.

The test registers and logs in Alice and Bob, then checks that Alice can create and retrieve her own note. It verifies that Bob cannot see Alice's note and receives `404 Not Found` when trying to update or delete it. Finally, Alice can still delete the note herself.

![Two-account authorization regression test](images/owasp-zap/two_accounts_testing.png)

## 8. Authentication Security Testing

The tests in Section 7 focus on whether authenticated users can access only their own data. This section focuses on how the API behaves when a JWT is absent, invalid, or expired, and identifies token revocation as a future improvement.  The following table describes common unsuccessful status code responses.  These are demonstrated throughout the SecureNotes application.  

|Status|Meaning|Example|
|--|--|--|
|400|Bad Request|Invalid JSON
|401|Unauthorized|Expired or revoked JWT
|404|Not Found|Note doesn't exist or doesn't belong to the user
|422|Unprocessable Entity|Malformed header or json
|429|Too Many Requests|Login rate limit exceeded|
|500|Internal Server Error|Unexpected application or database error
|503|Service Unavailable|Database connection temporarily unavailable

### 8.1 Requests Without Authentication

A request to `GET /notes` without an `Authorization` header is rejected. The observed response was `401 Unauthorized` with a JSON error message stating `Missing Authorization Header`.

![Postman response for GET /notes without a bearer token](images/owasp-zap/postman-get-note-unauthroized-response.png) 

### 8.2 Malformed or Modified Tokens

Malformed JWTs do not satisfy the authentication requirement. For example, a token with an invalid structure may be rejected because its expected segments cannot be parsed. The response status and message depend on how the token is malformed.

![Postman response to a malformed bearer token](images/owasp-zap/postman-create-unprocess-response.png)

A deliberately modified but correctly structured token should also be rejected if its signature no longer validates. 

![Postman - signature verification failed message](images/owasp-zap/postman-signature-verfication-failed.png)

### 8.3 Expired Tokens

SecureNotes configures JWT access tokens to expire 30 minutes after they are issued. An expired JWT is not accepted by endpoints protected with `@jwt_required()`. In the test shown below, the API returned `401 Unauthorized` with the message `Token has expired`.

![Postman - get note - expired token](images/owasp-zap/postman-expired-token.png)

### 8.4 Token Behavior After Logout

At the time of this review, SecureNotes has recently added a logout endpoint which includes a server-side JWT revocation list and a new table in the database. A client can discard its token, but an otherwise valid token could still be reused until it expires if the `DELETE /logout` endpoint is not used to immediately revoke its validity. A separate development [document](jwt-revocation.md) describes implementing and testing token revocation.

The steps to modify the code to accomidate a logout function include: 
- Updating models.py with the RevokeToken table definition 
- QLAcadamy ORM creates the table in the Neon PostreSQL database when init-db is ran 
- Addd the Flask endpoint code to handle logging out
  - Retrieve JWT metadata from the request 
  - Declare a SQLAcadamy ORM Object with the JWT unique identifier and the JWT expiration time 
  - Add this record to the database
  - Commit the changes to the database
  - Return a response to the user that they are logged out 
- Add the Flask-JWT-Extended function to handle processing of the JWT for every request which requries it 
  - Retrieve the jti from the JWT sent with the HTTP request by the user
  - Check to see if it exists in the Neon PostgreSQL database table Revoked_Token 
  - If it does, tell the Python Middleware to that the request will not be processed if a valid JWT is required by the HHTP request sent 

### 8.5 Error Handling in the Python Code 

As the application progressed, the need for better error handlng in the code grew.  Several functions now exist which allow the application to respond to several types of errors surrounding the issues of invalid JSON, unauthenticated or unauthorized users, database connection errors, or anything else.  

These are some details about the implementation.  

- Flask selects the most specific matching handler, so database errors go to their respective handlers instead of the generic Exception handler.
- The database handlers roll back the failed SQLAlchemy session.
- app.logger.exception() records the traceback on the server.
- HTTP errors keep their proper status codes instead of incorrectly becoming 500 errors.
- The client never receives database credentials, SQL statements, stack traces, or Python source paths.

The following error handling segment references the SQLAcadamy runtime wrapper exception OperationalError.  These functions follow a similar format.  The uncommited changes in the database are reverted, the error is logged, and a JSON response is sent back to the API user with a `503` status code.  

```python
  # Database operational failures
  @app.errorhandler(OperationalError)
  def handle_database_unavailable(error):
      db.session.rollback() 
      app.logger.exception("Database operational failure")

      return jsonify(
          error="Service Unavailable",
          message="The database is temporarily unavailable. "
                  "Please try again later."
      ), 503
```

Details of server errors involving general database errors, such as those dealing with individual records, will come from SQLAcadamy's ORM.  These error messages logged.  They are securely kept from the user and a JSON response is returned with a `500` status code.  

```python
  # Other database errors
  @app.errorhandler(SQLAlchemyError)
  def handle_database_error(error):
      db.session.rollback()
      app.logger.exception("Database error")

      return jsonify(
          error="Internal Server Error",
          message="A database operation could not be completed."
      ), 500
```
HTTP errors will now be receiving a JSON response containing a detailed message.  They are not logged.  These errors include things like missing JWT, malformed JSON, a missing Note, or too many login requests sent to the API from one client IP.

```python
  # HTTP errors: 400, 404, 405, 422, 429, etc.
  @app.errorhandler(HTTPException)
  def handle_http_error(error): 
      return jsonify(
          error=error.name,
          message=error.description
      ), error.code
```

Finally, in the same format as the preceeding functions, here is the Exception handler that catches all other application or server errors with a handler type.  Any other error which is not caught by error handling code look for a more specific cause is dealt with by this function.  The error is logged and generic information is returned to the user.  

```python
  # Any other unexpected application error
  @app.errorhandler(Exception)
  def handle_unexpected_error(error):
      app.logger.exception(error)

      return jsonify(
          error="Internal Server Error",
          message="An unexpected server error occurred."
      ), 500
```

### 8.6 Observations and Testing Limitations

The current tests establish rejection of missing and expired tokens, and provide an example of malformed-token rejection. They do not constitute a full authentication security assessment. In particular, token theft and refresh-token behavior require separate evaluation if those features become part of the application.

## 9. Implemented Controls and Recommended Security Improvements


### 9.1 Server-Side Resource Ownership Validation
### 9.2 Authentication and Token Validation
**JWT Revocation and Logout**

SecureNotes implements server-side JWT revocation through a `/logout` endpoint and a database-backed token revocation list. When an authenticated user logs out, the application's server records the JWT's unique identifier (`jti`) in the `revoked_tokens` table.

Subsequent requests using the revoked token are rejected with HTTP `401 Unauthorized`. A user may authenticate again using the same credentials and obtain a new JWT with a different identifier.

The functionality was verified using automated pytest tests covering successful authentication, token modification, logout, reauthentication, missing authentication credentials, and reuse of revoked tokens. All implemented tests passed.

These results demonstrate that SecureNotes can invalidate an access token before its normal 30-minute expiration period.

A remaining consideration is the lifecycle of revocation records. Since expired JWTs cannot be used for authentication, their database records can be deleted after expiration. A weekly Neon cleanup function is being developed to perform this maintenance automatically.

**Multiple-Session Token Revocation Testing**

An additional pytest test, `test_duplicate_logins`, was implemented to verify that SecureNotes handles multiple authentication sessions independently. The test authenticates the same user twice, generating two distinct JWT access tokens. Both tokens are initially accepted by the protected `/notes` endpoint.

The first token is subsequently revoked through the `/logout` endpoint. A follow-up request using the revoked token is rejected with HTTP `401 Unauthorized`, while the second token continues to receive HTTP `200 OK`.

This demonstrates that JWT revocation is performed at the individual token level rather than invalidating every session associated with the authenticated user.

### 9.3 HTTP Security Headers and CORS
### 9.4 Automated API Security Regression Tests

SecureNotes uses several forms of automated testing that are all based on the package pytest.  Tests are written as the code is written so that functionality is maintained deurring development of new features.  Security is a central focus when Testing JWT validation, the login/logout function, error handling, and Broken Object Level Authorization instances.  Here is an overview of how and where these tests are ran.  The tests connect to a tempoaray in memory database.  The tables for this database need to be built in each function.  No users initially exist therefore each test is responsible for first registering its test user(s).  

- `tests\test_app.py` 
  - Each test function in this file creates its own client application instances.
  - `GET /health` is verified as always returning a `200 OK` status
  - `POST /register` registers a user, asserts that the status code returned is 201 for the successful creation of a database object, and that the user ID is returned from the endpoint.  Next, the SQLAcadamy ORM entity for Users is queried to demonstrate the user exists.  The password is confirmed to be stored as a hash and not plaintext.  
  - `POST /login` is tested by registring a user, and then sending the same credentials usesd for the registration to `/login` as a POST JSON request.  The API response contains an access_token which is den devoded so taht the user ID contained in the JWT may be compared to  the registered user ID.  
  - `POST /notes` registers a user and then scucessfully creates a new note.  The SQLAcadamy ORM entity is queried for the note ID and the information returned is verfied against the inital data used to create the note: note content, note ID, and it contains a non null created_at timestamp.  
- `tests\test_app.py` 
  - This test uses a pytest fixture to create its connection to the application and database from conftest.py which is kept in the same directory
  - This is a demonstration of BOLA prevention: users may not see or modify another user's private notes.  
  - Alice creates a note and is also able to view the note 
  - Bob cannot see, modify, or delte Alice's note 
  - Alice is still able to update and then delete her note.
- `tests\test_logout.py`
  - These tests also use a pytest fixture to share a common application client and temporary, in-memory database connection. 
  - `GET /notes` with a valid JWT: a user is registed and logged in at `/login`.  A JWT is received which is then used as an Authorization header to send a GET request to view all notes associated with the user specified in the JWT.  An assertion is made that the request has been successful and returned status code `200 OK`. 
  - `GET /notes` is re-tested so that it fails appropriately.  First, the user is registered an dlogged in to be returned a valid JWT.  The JWT signature is modified and corrupted so that it becomes invalidated.  The tampered JWT is sent as an Authorization header to the /notes endpoint.  A status code of `422 UNPROCESSABLE ENTITY`.
  - `DELETE /logout` successfully logs a registered, logged in user out by revoking the JWT unique identity data.  This is confirmed by attempting to view notes with a revoked JWT header; this failes with `401 UNAUTHORIZED `.
  - The next test is to ensure that a new JWT is issued if a user logs out and then logs back in again.  
  - `DELETE /logout` is sent a request that is missing a JWT Authorization header and `401 UNAUTHORIZED` is returned because only logged in user may log out.  
  - `DELETE /logout` handles a JWT which is already revoked in a test that sees a registered user login, logout and then try to log out again.  Like the previous test, `401 UNAUTHROIZED` is returned. 
  - `DELETE /logout` is tested with an expired token and behaves the same: `401 UNAUTHORIZED`
  - `DELETE /logout` goes through a large test that confirms when a JWT is revoked it is done by the JWT uniwue identity instead of by the client or user.  We have a registered user login twice and revoke the first JWT.  The revoked JWT cannot view any notes.  The second and still valid JWT does continue to allow the user to view notes. 
- `tests\test_rate_limiting.py`
  - 

The test can be run maunally, locally with:

```powershell
python -m pytest -v
```

![Authorization pytest output from the command line](images/owasp-zap/pytest-cli.png)

The GitHub Actions `CI` workflow includes a `build-test` job that checks out the repository, configures Python, installs `requirements-dev.txt`, checks syntax, and runs pytest. In the currently checked workflow, pushes to branches and manual dispatch trigger this job; the `pull_request` trigger is for the main branch only.

![CI workflow triggers and job definition](images/owasp-zap/workflow-ci-yaml.png)

The step which runs actually pytest: 

![CI workflow step executing pytest](images/owasp-zap/workflow-ci-yaml-pytest.png)

The repository's branch-protection ruleset targets `main` and includes `build-test` among its required status checks. A required check strengthens the merge process, but only when the workflow actually runs and reports its status for the relevant commit.

![Branch-protection target for main](images/owasp-zap/github-workflow-branch-protection-target-branches.png)

![Required status checks in the branch-protection ruleset](images/owasp-zap/github-workflow-branch-protection.png)

The following screenshots show successful workflow executions associated with repository changes. Their role in this assessment is to demonstrate that the automated checks ran; the detailed pytest output provides more specific evidence of the authorization test itself.

![Successful GitHub Actions workflow following a push](images/owasp-zap/github-workflow-push.png)


![Successful GitHub Actions workflow following a merge](images/owasp-zap/github-workflow-successs.png)
 



## 10. STRIDE Threat Model Connections
- Spoofing: Broken authentication and token misuse
- Tampering: Unauthorized modification of another user's resources
- Repudiation: Audit logging and accountability
- Information disclosure: Unauthorized access to another user's notes
- Denial of service: Excessive or abusive requests
- Elevation of privilege: Unauthorized actions beyond a user's assigned permissions

## 11. Evaluation Against NIST SSDF Practices

This section should map the tests and remediation evidence to the relevant NIST Secure Software Development Framework practices without treating SSDF as a pass/fail penetration-testing checklist.

### PW.8: Test Executable Code to Identify Vulnerabilities
### RV.1: Identify and Confirm Vulnerabilities

**Container Dependency Vulnerability Remediation**

During the container image security assessment, Trivy identified six HIGH-severity findings associated with two OpenSSL vulnerabilities: CVE-2026-107494 and CVE-2026-124709. These findings affected three Debian packages: `openssl`, `libssl3t64`, and `openssl-provider-legacy`.

The affected image contained OpenSSL version `3.5.9-1~deb13u1`. Debian released a security update, `3.5.10-1~deb13u1`, addressing both vulnerabilities.

The remediation involved updating the container's operating-system dependencies, rebuilding the image, and repeating the Trivy vulnerability scan. The existing CI/CD security gate was retained to prevent images containing fixable HIGH or CRITICAL vulnerabilities from progressing through the release workflow.

This was verified successful after being pushed to the GitHub repository and merged into the main branch as it is deployed to AWS Elastic Container Registry (ECR).  The changes 


### RV.2: Assess, Prioritize, and Remediate Vulnerabilities

## 12. Lessons Learned and Limitations
- What automated scanning discovered
- What manual API testing discovered
- Limitations of unauthenticated scanning
- Security controls that should be incorporated into application development

## 13. Evidence and References
- ZAP HTML report
- GitHub Actions workflow and artifacts
- Browser and Postman screenshots
- Reproducible API requests
- OWASP documentation

---

## 14. Future Development and Additional Security Testing

Most DAST setup, automated scanning, authenticated scanning, and BOLA tests are already discussed in Sections 2–8. Retain this section only for genuinely new work or deferred verification, and cross-reference existing evidence rather than repeating it.

### 14.1 SecureNotes DAST Test Environment
### 14.2 Automated API Scan
### 14.3 JWT-Authenticated API Testing
### 14.4 Cross-User Note Authorization Tests
### 14.5 Findings, Remediation, and Regression Testing
### 14.6 CI/CD Integration and Evidence
