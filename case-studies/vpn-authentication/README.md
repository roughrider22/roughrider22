# Employee VPN Authentication Migration

## Executive brief

The project migrated employee VPN authentication from RSA to Microsoft Entra ID (formerly Azure AD) using SAML 2.0 and MFA. Contractors retained RSA authentication to preserve their existing sign-in process.

## Solution architecture

![Logical remote-access VPN architecture showing Cisco AnyConnect, Cisco ASA, Microsoft Entra ID, SAML 2.0, and Microsoft Authenticator](diagrams/vpn-saml-mfa-architecture.png)

*Logical diagram of the employee SAML/MFA sign-in path. The contractor RSA path is not shown.*

## Proof of concept and troubleshooting

I worked with Cisco TAC and the identity team to validate the SAML authentication handoff. The network operations team was the first pilot group.

A pilot user could not authenticate. We checked whether the request reached Azure.

![Original Microsoft SAML authentication error, redacted](evidence/vpn-saml-sign-in-error-redacted.png)

*Microsoft authentication error AADSTS700016 observed during testing.*

![Original Cisco AnyConnect (now Cisco Secure Client) HTTP 404 error, redacted](evidence/vpn-anyconnect-http404-redacted.png)

*HTTP 404 error observed in the Cisco AnyConnect (now Cisco Secure Client) login window.*

Firewall and Azure logs identified URL parsing errors before credential validation. An identity engineer removed the trailing slash from the configured URLs. The next attempt reached Azure authentication.

## Rollout and validation

We verified authentication and retained firewall access policies for connected employees.

We expanded the pilot to a second team, collected feedback, addressed MFA enrollment and prepared sign-in documentation for the service desk before the department-wide rollout.

## Business impact

We reduced annual RSA subscription costs by about **$30,000**. Contractors kept their existing sign-in process. Critical services stayed available during the rollout.

Troubleshooting separates the sign-in handoff, MFA prompt and application access to identify where the connection fails.
