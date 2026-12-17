# Terraform for TrailKart's Dynatrace configuration (provider: dynatrace-oss/dynatrace).
#
# Auth comes from environment variables, the approach the provider docs recommend:
#   DYNATRACE_ENV_URL         https://<env-id>.live.dynatrace.com
#   DYNATRACE_API_TOKEN       classic access token (settings.read, settings.write, ...)
#   DYNATRACE_PLATFORM_TOKEN  platform token, for platform resources such as buckets
#     (or DT_CLIENT_ID / DT_CLIENT_SECRET / DT_ACCOUNT_ID for an OAuth client)
#
#   terraform init && terraform plan
#
# Already have configuration you clicked together? Export it as HCL instead of
# rewriting it:  ./terraform-provider-dynatrace -export dynatrace_alerting
# (the binary lives under .terraform/providers/... after `terraform init`).

terraform {
  required_providers {
    dynatrace = {
      source  = "dynatrace-oss/dynatrace"
      version = "~> 1.0"
    }
  }
}

# Same alerting profile as the Monaco project, expressed in HCL.
resource "dynatrace_alerting" "trailkart" {
  name            = "TrailKart (production)"
  management_zone = ""

  rules {
    rule {
      include_mode     = "INCLUDE_ANY"
      tags             = ["app:trailkart"]
      delay_in_minutes = 0
      severity_level   = "AVAILABILITY"
    }
    rule {
      include_mode     = "INCLUDE_ANY"
      tags             = ["app:trailkart"]
      delay_in_minutes = 0
      severity_level   = "ERRORS"
    }
    rule {
      include_mode     = "INCLUDE_ANY"
      tags             = ["app:trailkart"]
      delay_in_minutes = 10
      severity_level   = "PERFORMANCE"
    }
  }
}

# A Grail bucket that keeps TrailKart logs for 90 days instead of 35.
resource "dynatrace_platform_bucket" "trailkart_logs" {
  name         = "trailkart_logs_90d"
  display_name = "TrailKart logs (90 days)"
  retention    = 90
  table        = "logs"
}
