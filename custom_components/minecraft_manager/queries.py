"""GraphQL documents shared by the integration and the tests."""

DISCOVER = "{ docker { containers(skipCache: true) { id names labels } } }"
STATUS_FIELDS = "id state status image imageId"
STATS = "subscription { dockerContainerStats { id cpuPercent memUsage memPercent netIO blockIO } }"
