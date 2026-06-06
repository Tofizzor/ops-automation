# Stack
## Frontend:
    ReactJS
    Javascript
    CSS - Tailwind, Shadcn

## Backend:
    Python
    Pydantic
    Gunicorn
    Websockets
    FastAPI

## Database:
    MongoDB

# Project description
Full-stack application that allows users to execute actions/intents from front end that triggers executions of any scripts on the server/host.

# Project requirements
## Full stack application that communicates via websocket connection 
## Sends c2s s2c messages to communicate 
## Application is designed to have a process running that has a UI that allows users to execute scripts on the server. This server can be local to the application backend or remote (Linux - connection via ssh or Windows - connection via WinRM).
## Single Page Application
## Can run any scripts written in shell, perl, python, powershell
## YAML configuration for each script
## Application can be deployed on any server/host with quick set up (docker?)

# User onboarding
## Allow sign in via google, github etc.
## New user only can view the UI and cannot execute anything and does not belong to a team

# User roles
    viewer - read-only
    operator - standard
    approver - ability to approve actions
    onboarder - access to CRUD of scripts
    admin - elevated access

# Team onboarding
## Allow admins to create teams that then users can be assigned to
## Team creation requires two fields - team name, region (APAC, EMEA, AMRS, GLOBAL)

# Intent/Actions logic and features
## Onboarding page where user can add their script
## Actions have action_type: display, modify, modify-critical:
    Display - action can be executed by any user with no approvals
    Modify - action can be executed by operators (needs approval) and admins which does not require approval
    Modify-critical - action can be executed by operators, admins (needs approval)
## Permitted actions
    view
    modify with approval
    modify without approval
    approve

# Intent onboarding
## Can onboard keyword or positional parameters
## Can accept multiple parameters

# Audit
## Tracks who approved the execution, who executed, what parameters used and what output the script provided. 

# Script & Intent onboarding
There will be three different environments - DEV, UAT, PROD
UAT and PROD will have beta environments as well
We will have an promotion functionality
Dev scripts can be onboarded from Dev to UAT beta to UAT
Prod - Uat -> Prod Beta -> Prod
Users will be able to test new versions in beta and when they happy, push it to prod
Only onboarders can modify and manage intents and scripts
Approvers can approve/decline promotions
Scripts can be - display, modify, modify-critical

# Intent permitted actions
1. view
2. modify with approval
3. modfy without approval
4. approve

# Features
Quick search of utilities and scripts for specific situations
Configuration of script execution
Form generation - to execute scripts
Status and output of script runs
Script execution & user permissions
Audit events
Request-Approval workflow
Downloadable output of script executions

# Workflow
Actions such as output, approval update, menu display, audit shoud happen via websocket - so that user sees the UI change live
Anything that is not displayed in UI will happen on API - DB CRUD