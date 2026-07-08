# LLM-D Inference Architecture

This document outlines the production-ready inference architecture deployed in the cluster using the Kubernetes Gateway API and the Inference Extension (GIE).

## Overview
This architecture uses an "Endpoint Picker" (EPP) pattern to ensure intelligent routing of inference requests, optimizing for KV-cache locality and performance.

### Component Breakdown
| Component | Responsibility |
| :--- | :--- |
| **Gateway** | Entry point for cluster traffic. |
| **HTTPRoute** | Traffic routing rules mapping paths to inference backends. |
| **InferencePool** | Logic abstraction managing a fleet of model-server pods. |
| **EPP (Endpoint Picker)** | The "brain" that selects the optimal pod for a specific request. |
| **Shadow Service** | DNS bridge enabling internal communication within the cluster. |

## Architectural Request Flow

The following flow illustrates how a request travels from the Agent to the Model Server:

```mermaid
graph TD
    Agent[Agent Pod] -->|1. Request /v1| Svc[inference-gateway Service]
    Svc -->|2. Route Match| HR[HTTPRoute]
    HR -->|3. Forward to Pool| IP[InferencePool]
    IP -->|4. Query| EPP[llm-epp Service]
    EPP -->|5. Return Best Pod| IP
    IP -->|6. Route| Model[Selected Model Pod]
