# Login Rate Limiting

## Security Problem

Rate-Limiting restricts the number of requests a client can make to a resource within a define period of time.  

Endpoints should be rate-limited so that attackers cannot use automated tools to abuse the system, instigate a **denial of sevice attack**, or exhaust resources.  You can also prevent brute-force attacks by limiting login attempts to guess passwords.  The typical response from a server is: `HTTP 429 Too Many Requests`.  It is not a replacement for authentication, authorization, or input validation.  

You can apply them in a few different spots: 
- Per IP Address
- Per authenticated user: 
- Per endpoint
- At the API gateway or reverse proxy 
- Application-level middleware 

## Threat Model

|STRIDE Category|Reason|
|--|--|
|Spoofing|Prevents brute-force attacks and credentials stuffing|
|Tampering|Does not prevent unathorized data modification|
|Repudiation|Can be logged to support auditing and investigations|
|Info Disclosure|Reduces efforts to obtain unathorized access| 
|**Denial of Service**|**Main threat prevented.**|
|Elevation of privilege|Does not directly prevent this.||

## Implementation

[Flask-Limiter](https://flask-limiter.readthedocs.io/en/stable/)

![Flask Limiter](images/rate-limiting/flask-limiter.png)

![Implemending Rate Limiting imports](images/rate-limiting/imports.png)

![Implemending Rate Limiting init](images/rate-limiting/initialiization.png)

![Implemending Rate Limiting in use](images/rate-limiting/in-use.png)

## Test Cases

![Testing out Rate Limiting](images/rate-limiting/testing.png)

Here are requests blocked by content length on all operations.  

![Regulating max content length](images/rate-limiting/app_config_update.png)

![Testing max content lenght](images/rate-limiting/testinig-max-content-length.png)

## Results

![Deployment](images/rate-limiting/deployment.png)

## Limitations and Residual Risk

Attackers may distribute requests across multiple IP addresses. Users sharing a public IP may also unintentionally share a rate-limit quota.

### Rate Limiting 
|Limit type|Advantage|Disadvantage
|--|--|--
|Per IP address|Works before a user is authenticated|Shared networks can cause false positives
|Per account|Less interference between existing users|Doesn't protect registration from new-account abuse
|Per IP + other abuse controls|Can balance availability and security|Requires more design and testing
|Global registration limit|Protects total server capacity|One attacker can exhaust the shared quota