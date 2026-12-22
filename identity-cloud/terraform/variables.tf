variable "tenant_id" {
  description = "The Azure Active Directory (Entra ID) tenant ID."
  type        = string
  default     = "00000000-0000-0000-0000-000000000000"
}

variable "vpn_app_name" {
  description = "Display name of the Enterprise Application for VPN SAML integration."
  type        = string
  default     = "Enterprise-VPN-Gateway-SAML"
}

variable "vpn_gateway_fqdn" {
  description = "Fully qualified domain name of the VPN gateway for SAML endpoints."
  type        = string
  default     = "vpn.corp.example.com"
}

variable "notification_email" {
  description = "Administrative notification email address for certificate and token expiry."
  type        = string
  default     = "identity-admin@corp.example.com"
}

variable "conditional_access_policy_state" {
  description = "Enforcement state of the Conditional Access Policy (enabled, disabled, enabledForReportingButNotEnforced)."
  type        = string
  default     = "enabledForReportingButNotEnforced"
  validation {
    condition     = contains(["enabled", "disabled", "enabledForReportingButNotEnforced"], var.conditional_access_policy_state)
    error_message = "The policy state must be 'enabled', 'disabled', or 'enabledForReportingButNotEnforced'."
  }
}

variable "security_groups" {
  description = "Map of Entra ID security groups to provision for VPN RBAC and MFA scoping."
  type = map(object({
    description = string
  }))
  default = {
    "VPN-MFA-Enforced" = {
      description = "Mandatory scope group for Conditional Access MFA enforcement across all VPN access profiles."
    }
    "VPN-Engineers" = {
      description = "Engineering profile group granting segmented access to production and staging subnets."
    }
    "VPN-Admins" = {
      description = "Privileged network and systems administrator profile granting full gateway management access."
    }
    "VPN-Standard" = {
      description = "Standard corporate user profile granting access to internal collaboration and corporate tools."
    }
  }
}

variable "emergency_access_user_ids" {
  description = "Object IDs of emergency access users excluded from the VPN policy."
  type        = set(string)
  default     = []
  nullable    = false
  validation {
    condition = alltrue([for id in var.emergency_access_user_ids :
      can(regex("(?i)^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", id)) && id != "00000000-0000-0000-0000-000000000000"
    ])
    error_message = "Use nonzero user object IDs."
  }
}
