output "vpn_application_id" {
  description = "Client ID (Application ID) of the Enterprise Application."
  value       = azuread_application.vpn_gateway.client_id
}

output "vpn_service_principal_id" {
  description = "Object ID of the Enterprise Application Service Principal."
  value       = azuread_service_principal.vpn_sp.object_id
}

output "vpn_saml_metadata_url" {
  description = "Entity ID / SAML metadata URI for the VPN gateway integration."
  value       = "https://${var.vpn_gateway_fqdn}/saml/metadata"
}

output "vpn_security_group_ids" {
  description = "Map of Security Group display names to their Entra ID Object IDs."
  value = {
    for name, group in azuread_group.vpn_groups : name => group.object_id
  }
}

output "conditional_access_policy_id" {
  description = "Object ID of the Conditional Access MFA Enforcement Policy."
  value       = azuread_conditional_access_policy.vpn_mfa_policy.id
}
