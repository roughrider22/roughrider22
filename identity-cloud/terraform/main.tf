terraform {
  required_version = ">= 1.5.0"
  required_providers {
    azuread = {
      source  = "hashicorp/azuread"
      version = "~> 2.47"
    }
  }
}

provider "azuread" {
  tenant_id = var.tenant_id
}

# -----------------------------------------------------------------------------
# 1. Entra ID Security Groups for VPN Access & MFA Enforcement
# -----------------------------------------------------------------------------
resource "azuread_group" "vpn_groups" {
  for_each         = var.security_groups
  display_name     = each.key
  description      = each.value.description
  security_enabled = true
  mail_enabled     = false
}

# -----------------------------------------------------------------------------
# 2. Enterprise Application for VPN SAML 2.0 Integration
# -----------------------------------------------------------------------------
resource "azuread_application" "vpn_gateway" {
  display_name     = var.vpn_app_name
  sign_in_audience = "AzureADMyOrg"

  identifier_uris = [
    "https://${var.vpn_gateway_fqdn}/saml/metadata"
  ]

  web {
    redirect_uris = [
      "https://${var.vpn_gateway_fqdn}/saml/acs"
    ]
  }

  feature_tags {
    enterprise            = true
    custom_single_sign_on = true
  }

  # RBAC App Roles for SAML assertion claims
  app_role {
    allowed_member_types = ["User"]
    description          = "Administrator role for privileged network management."
    display_name         = "VPN Administrator"
    id                   = "00000000-0000-0000-0000-000000000001"
    is_enabled           = true
    value                = "vpn.admin"
  }

  app_role {
    allowed_member_types = ["User"]
    description          = "Engineering role for development and staging infrastructure access."
    display_name         = "VPN Engineer"
    id                   = "00000000-0000-0000-0000-000000000002"
    is_enabled           = true
    value                = "vpn.engineer"
  }

  app_role {
    allowed_member_types = ["User"]
    description          = "Standard role for general corporate internal network access."
    display_name         = "VPN Standard User"
    id                   = "00000000-0000-0000-0000-000000000003"
    is_enabled           = true
    value                = "vpn.user"
  }
}

# Service Principal backing the Enterprise Application
resource "azuread_service_principal" "vpn_sp" {
  client_id                    = azuread_application.vpn_gateway.client_id
  app_role_assignment_required = true
  preferred_single_sign_on_mode = "saml"

  notification_email_addresses = [
    var.notification_email
  ]

  tags = [
    "WindowsAzureActiveDirectoryGalleryApplicationNonGallerySAMLLegacy",
    "EnterpriseApp"
  ]
}

# -----------------------------------------------------------------------------
# 3. RBAC App Role Assignments for Security Groups
# -----------------------------------------------------------------------------
resource "azuread_app_role_assignment" "admin_role_assignment" {
  app_role_id         = azuread_application.vpn_gateway.app_role_ids["vpn.admin"]
  principal_object_id = azuread_group.vpn_groups["VPN-Admins"].object_id
  resource_object_id  = azuread_service_principal.vpn_sp.object_id
}

resource "azuread_app_role_assignment" "engineer_role_assignment" {
  app_role_id         = azuread_application.vpn_gateway.app_role_ids["vpn.engineer"]
  principal_object_id = azuread_group.vpn_groups["VPN-Engineers"].object_id
  resource_object_id  = azuread_service_principal.vpn_sp.object_id
}

resource "azuread_app_role_assignment" "standard_role_assignment" {
  app_role_id         = azuread_application.vpn_gateway.app_role_ids["vpn.user"]
  principal_object_id = azuread_group.vpn_groups["VPN-Standard"].object_id
  resource_object_id  = azuread_service_principal.vpn_sp.object_id
}

# -----------------------------------------------------------------------------
# 4. Conditional Access Policy Enforcing MFA on VPN Application
# -----------------------------------------------------------------------------
resource "azuread_conditional_access_policy" "vpn_mfa_policy" {
  display_name = "CA-VPN-Gateway-Require-MFA"
  state        = var.conditional_access_policy_state

  lifecycle {
    precondition {
      condition     = var.conditional_access_policy_state != "enabled" || length(var.emergency_access_user_ids) > 0
      error_message = "Specify emergency access user object IDs before enabling enforcement."
    }
  }

  conditions {
    client_app_types = ["all"]

    applications {
      included_applications = [
        azuread_application.vpn_gateway.client_id
      ]
    }

    users {
      excluded_users = var.emergency_access_user_ids
      included_groups = [
        azuread_group.vpn_groups["VPN-MFA-Enforced"].object_id
      ]
    }
  }

  grant_controls {
    operator          = "OR"
    built_in_controls = ["mfa"]
  }
}
