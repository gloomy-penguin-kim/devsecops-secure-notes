"""Security-event tests. Place in tests/test_security_logging.py."""
import pytest 
import json
import uuid  

import security_events 

def test_rate_limits_register(client):   
    ENV_IP = {"REMOTE_ADDR": "192.0.2.25"}
 
    for i in range(20): 

        uid = str(uuid.uuid4()) + str(i)   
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

    uid = str(uuid.uuid4()) + str(21)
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



def test_rate_login(client, monkeypatch):    
    recorded = []
    monkeypatch.setattr(security_events.security_logger, "warning", recorded.append)
         
    credentials = {
        "username": "test_rate_login",
        "password": "local-test-password"
    }  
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
        assert credentials["password"] not in recorded[i]
        assert credentials["username"] not in recorded[i]
        
    response = client.post(
        "/login", 
        json=credentials 
    ) 
    assert response.status_code == 429
    assert response.json["error"] == "rate_limit_exceeded"
    assert len(recorded) == 6

    event = json.loads(recorded[5])

    assert event["event"] == "rate_limit.exceeded"
    assert event["reason"] == "request_limit"
    assert event["service"] == "securenotes"
    assert "timestamp" in event

    assert credentials["password"] not in recorded[5]
    assert credentials["username"] not in recorded[5] 


def test_oversized_registration(client):  

    response = client.post(
        "/register",
        json={
            "username": "test_oversized_registration",
            "password": "local-test-password" 
        }
    )

    assert response.status_code == 201

    response = client.post(
        "/register",
        json={
            "username": "test_oversized_registration",
            "password": "x" * 100_000
        }
    )

    assert response.status_code == 413