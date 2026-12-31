# Moving employee VPN access from RSA to Azure SAML

We wanted to reduce RSA subscription costs without changing how contractors signed in. We moved employees to Azure SAML with multifactor authentication (MFA) and kept contractors on RSA.

## Solution architecture

![Logical remote-access VPN architecture showing Cisco AnyConnect, Cisco ASA, Microsoft Entra ID, SAML 2.0, and Microsoft Authenticator](diagrams/vpn-saml-mfa-architecture.png)

*Logical diagram of the employee SAML/MFA sign-in path. The contractor RSA path is not shown.*

## Why we started with a small group

I had limited experience with Azure at the time. I needed to understand where the firewall handed off authentication to Azure.

I worked with Cisco TAC and our identity team on a proof of concept. We started with the network operations team. That gave us a small group of users who could walk us through what they saw when they connected.

## Where the sign-in stopped

One of our test users couldn’t sign in. The first question was whether the request had reached Azure for authentication.

![Original Microsoft SAML authentication error, redacted](evidence/vpn-saml-sign-in-error-redacted.png)

*Microsoft authentication error AADSTS700016 observed during testing.*

![Original Cisco AnyConnect (now Cisco Secure Client) HTTP 404 error, redacted](evidence/vpn-anyconnect-http404-redacted.png)

*HTTP 404 error observed in the Cisco AnyConnect (now Cisco Secure Client) login window.*

We reviewed the firewall and Azure logs. The firewall had trouble parsing the configured URLs. An engineer on the identity team removed the trailing slash from the URLs. On the next attempt, the connection reached the point where Azure could authenticate the user.

The request had stopped before Azure could check the user’s credentials.

## What we checked before expanding the rollout

Getting a sign-in prompt was one part of the job. We also had to carry over the firewall policies that controlled what employees could reach after they connected.

We expanded the pilot to a second team and collected feedback. MFA enrollment was one of the issues we had to account for. We documented the sign-in process and prepared the service desk before rolling it out to the rest of the department.

## What changed

We reduced annual RSA subscription costs by about **$30,000**. Contractors kept their existing sign-in process. Critical services stayed available during the rollout.

The lesson I took from the pilot was simple. When someone tells me the VPN doesn’t work, I ask how far they got. Did they see the sign-in page? Did they get an MFA prompt? Once connected, could they open the application? Each answer gives me a different place to start.
