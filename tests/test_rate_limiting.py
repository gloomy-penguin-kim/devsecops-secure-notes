"""Security-event tests. Place in tests/test_security_logging.py."""

import json

import security_events
from app import create_app
from models import db

import uuid 

def test_rate_limits_register():    
    app = create_app({
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
        "JWT_SECRET_KEY": "test-only-key-not-for-production",
    }) 

    ENV_IP = {"REMOTE_ADDR": "192.0.2.25"}

    with app.app_context():
        db.create_all()
        with app.test_client() as client:
            for i in range(20): 

                uid = str(uuid.uuid4())  
                credentials = {
                    "username": uid, 
                    "password": uid
                } 
                
                registered = client.post(
                    "/register", 
                    json=credentials,
                    environ_base=ENV_IP
                )
                assert registered.status_code == 201 

                
            uid = str(uuid.uuid4())  
            credentials = {
                "username": uid, 
                "password": uid
            }   
            registered = client.post(
                "/register", 
                json=credentials,
                environ_base=ENV_IP
            )
            assert registered.status_code == 429



def test_rate_login(monkeypatch):    
    recorded = []
    monkeypatch.setattr(security_events.security_logger, "warning", recorded.append)

    app = create_app({
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
        "JWT_SECRET_KEY": "test-only-key-not-for-production",
    }) 
     
    credentials = {
        "username": "alice",
        "password": "local-test-password"
    } 
    with app.app_context():
        db.create_all()
        with app.test_client() as client:
            for i in range(5):  

                response = client.post(
                    "/login", 
                    json=credentials 
                )   
                assert response.status_code == 401  
                assert len(recorded) == i + 1 
                event = json.loads(recorded[i])
                assert event["event"] == "auth.login_failed"
                assert event["reason"] == "invalid_credentials"
                assert event["service"] == "securenotes"
                assert "timestamp" in event
                assert "top-secret-test-password" not in recorded[0]
                assert "alice" not in recorded[0]
                
 
            response = client.post(
                "/login", 
                json=credentials 
            ) 
            
        assert response.status_code == 429  
        assert len(recorded) == 5 

