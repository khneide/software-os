# Rename the limiter count across clients

This is a settled wide mechanical migration. The exported limiter's `activeCount` getter becomes `runningCount` with the same live read-only observability and the same number. Keep runtime and declaration compatibility while migrating.

Two independent groups of consumers must migrate before removing `activeCount`: scheduling clients in the orchestration package and metric readers in the telemetry package. Groups share no dependencies. The orchestration acceptance checks verify the count while work is running. The telemetry acceptance checks verify the published gauge tracks the same count. Existing AVA, lint and type checks must remain green at every landing.
