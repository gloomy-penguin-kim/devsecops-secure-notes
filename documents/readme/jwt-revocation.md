
## Creating a Logout feature and Revoking a valid JWT

 
### Update `models.py`  

This `RevokedToken` `SQLAcadamy` entity will store an a unique identifier called a `jti` which will be assocated with each **JWT**.  I will store that identifier rather than the **JWT** itself.  Also, a UTC timestamp is automatically added to newly inserted records.  

```Python
from datetime import datetime, timezone

class RevokedToken(db.Model):
    __tablename__ = "revoked_tokens"

    jti = db.Column(
        db.String(36),
        primary_key=True
    )

    revoked_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )
```

### Modify Imports

`get_jwt` from `flask_jwt_extended` is now included.  This function will allow me to access other fields of the **JWT** besides the identity value such as the `jti` database column.   

The new `SQLAcadamy` object `RevokedToken` from `models` is added to the imports. 

![App.py imports](images/owasp-zap/app-py-imports.png)

### Sourcing the jti 

When the Flask-JWT-Extended function `create_access_token()` executes, several JWT claims are automatically generated, including:

|Claim|Purpose|Example
|--|--|--|
|sub|User identity|"3"
|jti|Unique token identifier|UUID string
|iat|Time issued|Unix timestamp
|nbf|Not valid before|Unix timestamp
|exp|Expiration time|Unix timestamp
|type|Token type|"access"

Since this information are already associated with the JWT, it just needs to be accessed from the application code and then stored in the database.  This function will be performed when a validated user sends a request to `DELETE /logout`.  


### Configure the JWTManager 

This is added to `App.py` to test if a **JWT** contains a **jti** which has been revoked and stored in the `RevokedToken` database table.  The `@jwt.token_in_blocklist_loader` annotation belongs to the Python module library `flask_jwt_extended` and is accessed with the `JWTManager` variable named `jwt`.  It will process this function for every API call which requires a valid **JWT** for its operation.  

```python 
jwt = JWTManager(app)

@jwt.token_in_blocklist_loader
def is_token_revoked(jwt_header, jwt_payload):
    jti = jwt_payload["jti"]

    return db.session.get(
        RevokedToken, jti
    ) is not None
```

### Add the logout endpoint 

This endpoint `/logout` is called with the HTTP method `delete` as the first line of code declares.  A `@jwt_required` annotation tells the **Flask** framework and `flask_jwt_extended` library that a valid **JWT** token in the Authroization header is necessary for successful operation of the function.  The first line of the function shows how to use the function `get_jwt()`.  A **Python** dictionary is returned and the value for `jti` is accessed and stored in the `jti` variable.  The `SQLAcadamy` adds a record to the `RevokedToken` table in the **Neon** **PostgreSQL** database.  The transaction is commited.  The response is in the format of JSON and returns a successufl message to the user if there was no error.  

```python
@app.delete("/logout")
@jwt_required()
def logout():
    jti = get_jwt()["jti"]

    db.session.add(RevokedToken(jti=jti))
    db.session.commit()

    return jsonify(
        message="Token successfully revoked"
    ), 200
```

### Regression Testing

Here is the SecureNotes regression testing plan for RevokedToken.  Each example has been tested with the application protocol interface (API) testing software Postman.  

|Test|Expected HTTP status
|--|--|
|Login again and use a new JWT|200
|Use valid JWT to read /notes|200
|Logout with valid JWT|200
|Attempt /logout without JWT|401
|Reuse revoked JWT on /notes|401
|Expired Token|401






