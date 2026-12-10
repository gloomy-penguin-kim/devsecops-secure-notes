### Architecture Decision: Transition from ECS Fargate to Amazon Lightsail

**Status:** Accepted

**Context**

SecureNotes was initially deployed using Amazon ECS Fargate to demonstrate serverless container execution, AWS IAM authorization, secrets management, network configuration, runtime security logging, and CloudWatch monitoring.

Although the Fargate deployment experiments were successful, maintaining a continuously available production service using this architecture introduced additional infrastructure requirements, administrative complexity, and potential recurring costs.

**Decision**

Amazon Lightsail Container Services was selected as the production hosting environment.

Lightsail provides predictable monthly pricing, a managed HTTPS endpoint, container health checks, and deployment version management without requiring separately managed load balancing infrastructure.

The selected Nano container service costs approximately $7 per month before ancillary charges.

**Consequences**

The transition reduces infrastructure complexity and recurring hosting expenses while preserving the project's primary DevSecOps objectives.

The decision accepts reduced flexibility in network configuration, runtime monitoring, secret injection, and infrastructure orchestration.

Existing ECS Fargate experiments remain documented as evidence of alternative infrastructure implementation and security validation. The obsolete ECS cluster and associated CloudWatch log group were subsequently removed.

**Rationale**

The infrastructure was selected according to the application's operational requirements, security objectives, expected workload, and financial constraints rather than maximizing architectural complexity.