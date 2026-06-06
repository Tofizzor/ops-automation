"""
Team onboarding (Plan 4.2).

System admins create teams (name + region: APAC, EMEA, AMRS, GLOBAL) and manage
membership. Users request to join; admins approve or remove members.

Implementation lives in:
  - backend/models/team.py
  - backend/db/repositories/teams_repo.py
  - backend/api/teams_api.py
  - frontend/src/components/admin/Teams.jsx

Full RBAC enforcement arrives in Plan 4.3 (backend/auth/rbac.py).
"""
