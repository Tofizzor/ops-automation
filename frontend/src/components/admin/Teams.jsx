import { useCallback, useEffect, useState } from "react";
import {
  approveMember,
  createTeam,
  fetchPendingRequests,
  fetchRegions,
  fetchTeams,
  removeMember,
  requestJoinTeam,
} from "../../lib/teams";

function teamKey(team, region) {
  return `${team}::${region}`;
}

export default function Teams({ user, onMembershipChange }) {
  const isAdmin = Boolean(user?.is_admin);
  const authenticated = Boolean(user?.authenticated);

  const [teams, setTeams] = useState([]);
  const [regions, setRegions] = useState(["APAC", "EMEA", "AMRS", "GLOBAL"]);
  const [pending, setPending] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [message, setMessage] = useState(null);

  const [newTeam, setNewTeam] = useState("");
  const [newRegion, setNewRegion] = useState("GLOBAL");
  const [joinSelection, setJoinSelection] = useState("");

  const memberKeys = new Set(
    (user?.user_teams ?? []).map((entry) => teamKey(entry.team, entry.region))
  );

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [teamList, regionMeta] = await Promise.all([fetchTeams(), fetchRegions()]);
      setTeams(teamList);
      if (regionMeta?.regions?.length) {
        setRegions(regionMeta.regions);
        setNewRegion(regionMeta.regions[0]);
      }
      if (isAdmin) {
        const requests = await fetchPendingRequests();
        setPending(requests);
      } else {
        setPending([]);
      }
    } catch (err) {
      setError(err.message ?? String(err));
    } finally {
      setLoading(false);
    }
  }, [isAdmin]);

  useEffect(() => {
    if (authenticated) {
      load();
    } else {
      setLoading(false);
    }
  }, [authenticated, load]);

  async function handleCreateTeam(event) {
    event.preventDefault();
    setMessage(null);
    setError(null);
    try {
      await createTeam({ team: newTeam.trim(), region: newRegion });
      setNewTeam("");
      setMessage("Team created.");
      await load();
    } catch (err) {
      setError(err.message ?? String(err));
    }
  }

  async function handleRequestJoin(event) {
    event.preventDefault();
    setMessage(null);
    setError(null);
    try {
      const [team, region] = joinSelection.split("::");
      await requestJoinTeam({ team, region });
      setMessage("Join request submitted. An admin must approve it.");
      await load();
    } catch (err) {
      setError(err.message ?? String(err));
    }
  }

  async function handleApprove(request) {
    setMessage(null);
    setError(null);
    try {
      await approveMember({
        team: request.team,
        region: request.region,
        user_name: request.user_name,
      });
      setMessage(`Approved ${request.user_name} for ${request.team} (${request.region}).`);
      await load();
      onMembershipChange?.();
    } catch (err) {
      setError(err.message ?? String(err));
    }
  }

  async function handleRemove(team, region, userName) {
    setMessage(null);
    setError(null);
    try {
      await removeMember({ team, region, user_name: userName });
      setMessage(`Removed ${userName} from ${team} (${region}).`);
      await load();
      onMembershipChange?.();
    } catch (err) {
      setError(err.message ?? String(err));
    }
  }

  if (!authenticated) {
    return (
      <section className="card teams-card">
        <h2>Teams</h2>
        <p className="teams-muted">Sign in to view teams or request membership.</p>
      </section>
    );
  }

  return (
    <section className="card teams-card">
      <h2>Teams</h2>
      <p className="teams-muted">
        Your teams:{" "}
        {user.user_teams?.length
          ? user.user_teams.map((t) => `${t.team} (${t.region})`).join(", ")
          : "none (view-only until assigned)"}
      </p>

      {loading && <p className="teams-muted">Loading teams…</p>}
      {error && (
        <p className="teams-error" role="alert">
          {error}
        </p>
      )}
      {message && <p className="teams-success">{message}</p>}

      <form className="teams-form" onSubmit={handleRequestJoin}>
        <h3>Request to join a team</h3>
        <div className="teams-row">
          <label>
            Team
            <select
              value={joinSelection}
              onChange={(e) => setJoinSelection(e.target.value)}
              required
            >
              <option value="">Select a team…</option>
              {teams.map((t) => (
                <option
                  key={teamKey(t.team, t.region)}
                  value={teamKey(t.team, t.region)}
                  disabled={memberKeys.has(teamKey(t.team, t.region))}
                >
                  {t.team} ({t.region})
                </option>
              ))}
            </select>
          </label>
          <button type="submit" disabled={!joinSelection}>
            Request to join
          </button>
        </div>
      </form>

      {isAdmin && (
        <div className="teams-admin">
          <form className="teams-form" onSubmit={handleCreateTeam}>
            <h3>Admin — create team</h3>
            <div className="teams-row">
              <label>
                Team name
                <input
                  type="text"
                  value={newTeam}
                  onChange={(e) => setNewTeam(e.target.value)}
                  placeholder="e.g. Platform Ops"
                  required
                />
              </label>
              <label>
                Region
                <select value={newRegion} onChange={(e) => setNewRegion(e.target.value)}>
                  {regions.map((r) => (
                    <option key={r} value={r}>
                      {r}
                    </option>
                  ))}
                </select>
              </label>
              <button type="submit" disabled={!newTeam.trim()}>
                Create team
              </button>
            </div>
          </form>

          <div className="teams-pending">
            <h3>Admin — pending join requests</h3>
            {pending.length === 0 ? (
              <p className="teams-muted">No pending requests.</p>
            ) : (
              <ul className="teams-list">
                {pending.map((req) => (
                  <li key={`${req.user_name}-${teamKey(req.team, req.region)}`}>
                    <span>
                      <strong>{req.user_name}</strong> → {req.team} ({req.region})
                    </span>
                    <button type="button" onClick={() => handleApprove(req)}>
                      Approve
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>

          <div className="teams-directory">
            <h3>Admin — remove member</h3>
            <p className="teams-muted">
              Enter the user&apos;s OAuth email (user_name) to remove them from a team.
            </p>
            <RemoveMemberForm teams={teams} onRemove={handleRemove} />
          </div>
        </div>
      )}

      {!loading && teams.length > 0 && (
        <div className="teams-directory">
          <h3>All teams</h3>
          <ul className="teams-list teams-list-plain">
            {teams.map((t) => (
              <li key={teamKey(t.team, t.region)}>
                {t.team} <span className="teams-tag">{t.region}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}

function RemoveMemberForm({ teams, onRemove }) {
  const [selection, setSelection] = useState("");
  const [userName, setUserName] = useState("");

  return (
    <form
      className="teams-row"
      onSubmit={(e) => {
        e.preventDefault();
        const [team, region] = selection.split("::");
        onRemove(team, region, userName.trim());
        setUserName("");
      }}
    >
      <label>
        Team
        <select value={selection} onChange={(e) => setSelection(e.target.value)} required>
          <option value="">Select…</option>
          {teams.map((t) => (
            <option key={teamKey(t.team, t.region)} value={teamKey(t.team, t.region)}>
              {t.team} ({t.region})
            </option>
          ))}
        </select>
      </label>
      <label>
        User email
        <input
          type="email"
          value={userName}
          onChange={(e) => setUserName(e.target.value)}
          placeholder="user@example.com"
          required
        />
      </label>
      <button type="submit" disabled={!selection || !userName.trim()}>
        Remove
      </button>
    </form>
  );
}
