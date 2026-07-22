# Agent Skills Documentation

## Available Skills

### 1. Prometheus Alert Rule Generator & Linter (`prometheus-alert-generator`)
* **Trigger Keywords:** `prometheus`, `alert`, `resource`, `memory`, `cpu`, `usage`
* **Purpose:** Automatically generates and lints Kubernetes-compatible `PrometheusRule` custom resource YAML blocks based on natural language requests.
* **Execution Layer:** Pure Python (utilizing `PyYAML` and structured dictionary generation). Completely deterministic, eliminating LLM hallucination risks in monitoring configurations.
* **Supported Variations:**
  * **Default / CPU Usage:** Generates warning-level rate queries for container CPU consumption.
  * **Memory Usage:** Automatically detects keywords like `memory` to generate working set byte threshold expressions.
  * **Severity Levels:** Automatically adjusts alert severity labels (e.g., `warning` vs `critical`) based on user prompts.

---

## Skill Architecture Guidelines
* **Application-Layer Processing:** Skills should avoid heavy shell subprocesses or container CLI dependencies (`minikube`, `docker build`) inside agent runtimes to prevent permission and environment configuration hurdles.
* **Deterministic Output:** Use structured data formatting and validation libraries (like `PyYAML`) to ensure outputs conform to target Kubernetes and observability operator schemas every time.
