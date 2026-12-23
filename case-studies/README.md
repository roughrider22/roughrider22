# Case studies

[← Portfolio](../README.md)

## [What happens when we pull an uplink?](layer-2-resiliency/)

When the airport parking network went down, staff had to process payments manually. Drivers waited longer to get out.

The speed upgrade gave us more capacity. The part I wanted to prove was whether traffic could still get through if we lost a link. I included that test in the implementation plan I submitted with the change.

## [Moving employee VPN access from RSA to Azure SAML](vpn-authentication/)

We wanted to reduce RSA subscription costs without changing how contractors signed in. We moved employees to Azure SAML with multifactor authentication (MFA) and kept contractors on RSA.

The lesson I took from the pilot was simple. When someone tells me the VPN doesn’t work, I ask how far they got. Did they see the sign-in page? Did they get an MFA prompt? Once connected, could they open the application? Each answer gives me a different place to start.
