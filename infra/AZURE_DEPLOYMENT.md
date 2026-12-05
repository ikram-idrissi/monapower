# MONAPOWER Azure container deployment

This directory documents the controlled migration path. The existing resources
remain intact and are the rollback target until a separately approved cutover.
The currently inspected resources are `monapower-web` (Linux Python 3.14,
Austria East), `monapower-mysql` (MySQL Flexible Server 8.4),
`monapowermedia26` (private `media` container), and `monapowerkv-ae26`.
The requested Azure SQL, ACR, Container Apps, Functions, Foundry, and Document
Intelligence resources were not present in the last Azure inventory.

## Required settings

### Container App

| Setting | Purpose |
| --- | --- |
| `DJANGO_SECRET_KEY` | Set through a Key Vault secret reference. |
| `DEBUG` | `False`. |
| `DJANGO_ALLOWED_HOSTS` | The Container App FQDN and any approved custom domains. |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | HTTPS origins for the Container App and custom domains. |
| `DB_ENGINE` | Keep `mysql` until Azure SQL cutover approval; then `sqlserver`. |
| `DB_HOST`, `DB_NAME` | SQL Server FQDN and database name when `DB_ENGINE=sqlserver`. |
| `DB_AUTHENTICATION` | `ActiveDirectoryMSI` for a system-assigned managed identity. |
| `AZURE_STORAGE_ENABLED` | `true`. |
| `AZURE_STORAGE_ACCOUNT_NAME` | Existing private media account name. |
| `AZURE_STORAGE_CONTAINER` | Existing private media container (currently `media`). |
| `PORT` | `8000` unless the Container App ingress target is changed. |

### Function App

Use Functions runtime v4, Python 3.14 on Flex Consumption. The Python
worker-only container path is currently a Microsoft preview for OS-level
dependencies; Azure supplies the Functions host. Linux Consumption is limited
to Python 3.12. Build the worker image with `functions.Dockerfile` and
`function-requirements.txt`. Do not set `FUNCTIONS_WORKER_RUNTIME` or
`FUNCTIONS_EXTENSION_VERSION` for the Flex worker-container app; set
`AzureWebJobsScriptRoot=/home/site/wwwroot` instead.

Configure:

- `AZURE_STORAGE_CONTAINER`, `AZURE_STORAGE_ACCOUNT_NAME`.
- Identity-based `AzureWebJobsStorage__accountName` set to the existing storage
  account and `AzureWebJobsStorage__credential=managedidentity` (or explicit
  service endpoint settings if custom endpoints are used). The Blob trigger
  connection must use the same identity-based connection configuration.
- `DB_ENGINE=sqlserver`, `DB_HOST`, `DB_NAME`, `DB_AUTHENTICATION=ActiveDirectoryMSI`.
- `FOUNDRY_PROJECT_ENDPOINT`, `AZURE_AI_MODEL_DEPLOYMENT_NAME`, and
  `DOCUMENTINTELLIGENCE_ENDPOINT` only when remote AI has been verified as
  processing in Austria East. The Foundry code path uses managed identity,
  calls Document Intelligence `prebuilt-layout`, sends OCR text to the selected
  Foundry model, validates cited evidence, and stores review-required JSON.
- With remote AI disabled, the Function reads the PDF text layer locally and
  applies conservative known-label extraction. Scanned/image-only documents
  remain flagged for manual OCR and human review; no cloud AI request is made.
- `PDF_MAX_BYTES` to cap processing size and cost.
- `PDF_AI_REMOTE_ENABLED=false` until the model's actual inference location is
  verified as Austria East. Keep it false under the current regional inventory.
- The code ignores the remote-enable flag unless `FOUNDRY_REGION=austriaeast`,
  `DOCUMENTINTELLIGENCE_REGION=austriaeast`, and
  `FOUNDRY_DEPLOYMENT_TYPE=standard` are also set. These are safeguards, not
  proof of service availability; verify the actual Azure resource and model SKU
  before setting them.

Do not put connection strings or keys into this file. Configure sensitive
values as Key Vault references when a secret is unavoidable. Prefer managed
identity for SQL, Blob, Foundry, and Document Intelligence.

## Minimum role assignments to provision and verify

- Container App managed identity: `Storage Blob Data Contributor` on the media
  container/account; Azure SQL database roles `db_datareader` and `db_datawriter`.
- Function managed identity: `Storage Blob Data Owner` and
  `Storage Queue Data Contributor` on the storage account used by the Blob
  trigger and Functions host. The trigger identity also needs blob read access
  to monitored documents; the Blob Data Owner assignment above covers that
  access. Add `Storage Table Data Contributor` only if the selected Functions
  extensions actually use Azure Tables. Grant `Foundry User` at the Foundry
  project scope, `Cognitive Services User` at the Document Intelligence
  resource scope, and Azure SQL `db_datareader`/`db_datawriter` in the app DB.
- Key Vault references: `Key Vault Secrets User` scoped to the existing vault
  for each identity that resolves Key Vault references.
- A separate migration identity may receive schema privileges only for the
  approved migration window; do not grant DDL rights to runtime identities.

The existing App Service identity currently has `Storage Blob Data Contributor`
scoped to the `media` container. Reuse of that container by Functions may require
broader account-level host roles for its trigger runtime; review the scope and
cost implications before assigning them. Do not grant SQL DDL roles to runtime
identities. Validate role names against the Functions identity-based connection
requirements for the chosen extension and host-storage configuration.

## Region, data residency, and cost gate

Container Apps, ACR, and Azure SQL are available in Austria East according to
the last provider metadata inspection. A fresh Azure provider query for
`Microsoft.CognitiveServices/accounts` does not list Austria East, and the
current Microsoft Foundry project-region list also omits it. Therefore the
Foundry + Document Intelligence pipeline must not be enabled for MONAPOWER's
PDFs under the current residency requirement. Do not substitute a global or EU
data-zone AI deployment: neither guarantees that inference remains in Austria.

The residency-preserving Azure fallback to investigate is a self-hosted
open-source OCR/model endpoint in Austria East (for example, a scale-to-zero
Azure Container App) with Functions sending documents only to that endpoint.
This is not yet implemented or costed; model size, cold-start time, memory,
accuracy, and compute charges need a small representative benchmark before it
can replace the current hosted AI calls. Until then, keep automatic AI
processing disabled rather than forwarding PDFs outside Austria East.

Azure cost-usage records were returned, but their cost and usage fields were
null; the CLI did not expose the Azure for Students credit balance, and no
subscription budgets were listed. Existing billable resources remain the B1
App Service plan, MySQL Flexible Server, Blob Storage, and Key Vault. Do not
create new services until an Azure Pricing Calculator estimate is reviewed
for the selected region/SKU and a monthly spend cap is agreed. Consumption
plans can scale to zero, but SQL capacity and AI model hosting can still create
ongoing charges.

For a 30-day catalogue-price illustration retrieved 2026-11-29 from the
Microsoft Retail Prices API (USD, before student credits/tax): Azure SQL
Database Single Basic in Austria East is about `$0.16/day` (`~$4.80/month`),
and ACR Basic is about `$0.17/day` (`~$5.10/month`). The SQL Basic capacity is
not yet validated against the actual MySQL database size or load. Container
Apps and Flex Functions are usage-metered and cannot be given a reliable monthly
total until the local model size, memory/CPU, request volume, and log retention
are selected. The Azure Pricing Calculator and the subscription's live Cost
Analysis must be checked before provisioning; these catalogue figures are not
a total estimate or a quote.

## Safe deployment sequence

1. Export and verify a restorable Azure MySQL backup; inventory row counts, current
   migrations, users, and Blob file references. Never use local `db.sqlite3` as
   a production source.
2. Provision Azure SQL in a non-production target and configure its Microsoft
   Entra administrator. Create the Container App and Function identities; grant
   only the roles above. No production resource is changed at this step.
3. Apply reviewed Django migrations to the empty target, then run the guarded
   data-copy command with explicit backup attestation. Run its read-only
   `--verify` mode to compare row counts for every included table; also check
   foreign-key coverage, users, and file paths independently. Run functional
   tests against the target before proceeding.
4. Build the app image and deploy it to a new Container App revision with
   ingress TLS enabled. Keep the existing App Service active. Test PDFs and the
   real AI service with clearly designated test documents.
5. Only after user approval, route traffic to Container Apps. Keep MySQL and the
   old App Service untouched for the agreed rollback window. Do not dual-write
   user transactions during the cutover unless a separately tested strategy is
   approved.

## Build and deploy commands (prepared, not executed)

```powershell
docker build -t <acr-name>.azurecr.io/monapower:<release-tag> .
az acr login --name <acr-name>
docker push <acr-name>.azurecr.io/monapower:<release-tag>

docker build --platform linux/amd64 -f functions.Dockerfile \
  -t <acr-name>.azurecr.io/monapower-functions:<release-tag> .
docker push <acr-name>.azurecr.io/monapower-functions:<release-tag>
```

The Flex Consumption worker-container feature is currently preview. Create the
Function App with the worker image only after reviewing the preview limits and
the per-region price estimate. The worker's Python 3.14 artifact is checksum
verified during image build.

Create/update Azure resources only after selecting SKUs and reviewing the
Azure Pricing Calculator estimate. Deploy a new Container App revision; do not
replace or delete the existing App Service during validation.
