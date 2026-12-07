# SecureNotes
### A valid token isn't proof of authorization.

**What happens when an authenticated user requests something they don't own?**

SecureNotes began as a small Flask application for storing private notes. Its real purpose became something more interesting: exploring what it takes to establish trust in an application, its development pipeline, and the container artifact that eventually leaves that pipeline.

A valid JWT proves something about a user's authentication. It does not prove ownership of a requested resource.

That distinction drives the application's object-level authorization tests. Alice creates a note. Bob authenticates successfully. Bob attempts to modify Alice's note. The API must reject him, but that's only half the requirement. Alice's original content must also remain unchanged.

The same question extends beyond the application:

- Can an automated test distinguish a rejected attack from one that produced an unauthorized side effect?
- What does a passing vulnerability scan actually prove, especially when known vulnerabilities remain?
- How can we establish that a published container is the artifact that passed security validation?
- Where should an automated pipeline refuse to continue, and where must an engineer make an explicit risk decision?

SecureNotes uses pytest, Semgrep, Trivy, OWASP ZAP, GitHub Actions, Docker, Cosign, and AWS to explore these questions through executable controls and verifiable evidence.

**The goal is not to claim that the application is perfectly secure. The goal is to make its security decisions visible, testable, and open to challenge.**