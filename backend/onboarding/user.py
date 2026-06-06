"""
Model to onboard users to the system
User can be onboarded via Google, GitHub, or email
Once users log in, they can request to be added to a team
User can be added to a team by an admin of the team or the system admin
Users have different roles:
    viewer - read-only
    operator - standard
    onboarding - ability to onboard scripts and intents
    approver - ability to approve actions
    admin - elevated access

Users can be removed from a team by an admin of the team or the system admin
System is able to gather user information and roles to display on the UI
"""