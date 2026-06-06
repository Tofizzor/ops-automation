import { useEffect, useState } from "react";

import { fetchRegions } from "../../lib/teams";

import { onboardScript, upsertIntent } from "../../lib/onboarding";

import ParamConfigEditor, { buildIntentConfigPayload } from "./ParamConfigEditor";



const ACTION_TYPES = ["display", "modify", "modify-critical"];



export default function ScriptOnboard() {

  const [regions, setRegions] = useState(["GLOBAL"]);

  const [loadingRegions, setLoadingRegions] = useState(true);

  const [submitting, setSubmitting] = useState(false);

  const [error, setError] = useState(null);

  const [message, setMessage] = useState(null);

  const [created, setCreated] = useState(null);



  const [team, setTeam] = useState("");

  const [region, setRegion] = useState("GLOBAL");

  const [actionType, setActionType] = useState("display");

  const [scriptFile, setScriptFile] = useState(null);

  const [parameters, setParameters] = useState([]);

  const [intentId, setIntentId] = useState("");

  const [intentName, setIntentName] = useState("");

  const [intentDesc, setIntentDesc] = useState("");

  const [category, setCategory] = useState("Onboarded");

  const [subcategory, setSubcategory] = useState("General");



  useEffect(() => {

    let alive = true;

    fetchRegions()

      .then((meta) => {

        if (!alive) return;

        const opts = meta?.regions?.length ? meta.regions : ["GLOBAL"];

        setRegions(opts);

        setRegion(opts[0]);

      })

      .catch(() => {

        if (!alive) return;

        setRegions(["GLOBAL"]);

        setRegion("GLOBAL");

      })

      .finally(() => {

        if (alive) setLoadingRegions(false);

      });

    return () => {

      alive = false;

    };

  }, []);



  const hasInvalidParamNames = parameters.some((row) => row.param_name?.trim() === "");



  async function handleSubmit(event) {

    event.preventDefault();

    if (!scriptFile || hasInvalidParamNames) return;



    setSubmitting(true);

    setError(null);

    setMessage(null);

    setCreated(null);



    const configPayload = buildIntentConfigPayload(parameters, intentId);

    const formData = new FormData();

    formData.append("team", team.trim());

    formData.append("region", region);

    formData.append("action_type", actionType);

    formData.append("script_file", scriptFile);

    formData.append("config_json", JSON.stringify(configPayload));

    formData.append("intent_id", intentId.trim());

    formData.append("intent_name", intentName.trim());

    formData.append("intent_desc", intentDesc.trim());

    formData.append("category", category.trim() || "Onboarded");

    formData.append("subcategory", subcategory.trim() || "General");



    try {

      const onboarded = await onboardScript(formData);

      setCreated(onboarded);

      setMessage(

        `Script onboarded as ${onboarded.script_id} (${onboarded.version}), intent ${onboarded.intent_id}.`

      );

    } catch (err) {

      setError(err.message ?? String(err));

    } finally {

      setSubmitting(false);

    }

  }



  async function handleIntentUpsert(event) {

    event.preventDefault();

    if (!created?.script_id || !intentId.trim() || !intentName.trim()) return;

    setSubmitting(true);

    setError(null);

    setMessage(null);

    try {

      const updated = await upsertIntent({

        script_id: created.script_id,

        intent_id: intentId.trim(),

        intent_name: intentName.trim(),

        intent_desc: intentDesc.trim(),

        category: category.trim() || "Onboarded",

        subcategory: subcategory.trim() || "General",

        action_type: actionType,

      });

      setMessage(

        `Intent ${updated.intent_id} saved on ${updated.script_id} (total intents: ${updated.total_intents}).`

      );

    } catch (err) {

      setError(err.message ?? String(err));

    } finally {

      setSubmitting(false);

    }

  }



  return (

    <section className="card onboard-card">

      <h2>Script Onboarding</h2>

      <p className="onboard-subtitle">

        Upload a script (or archive) and define its run parameters. The platform stores a generated{" "}

        <code>config.yaml</code> with your script artifacts.

      </p>



      {loadingRegions ? <p className="teams-muted">Loading region metadata…</p> : null}

      {error ? (

        <p className="teams-error" role="alert">

          {error}

        </p>

      ) : null}

      {message ? <p className="teams-success">{message}</p> : null}



      <form className="form onboard-form" onSubmit={handleSubmit}>

        <label>

          Team

          <input

            type="text"

            value={team}

            onChange={(e) => setTeam(e.target.value)}

            placeholder="e.g. Platform Ops"

            required

          />

        </label>



        <label>

          Region

          <select value={region} onChange={(e) => setRegion(e.target.value)} disabled={loadingRegions}>

            {regions.map((item) => (

              <option key={item} value={item}>

                {item}

              </option>

            ))}

          </select>

        </label>



        <label>

          Action type

          <select value={actionType} onChange={(e) => setActionType(e.target.value)}>

            {ACTION_TYPES.map((item) => (

              <option key={item} value={item}>

                {item}

              </option>

            ))}

          </select>

        </label>



        <label>

          Script file or archive

          <input

            type="file"

            onChange={(e) => setScriptFile(e.target.files?.[0] ?? null)}

            required

          />

        </label>



        <ParamConfigEditor parameters={parameters} onChange={setParameters} />



        <label>

          Intent id (optional)

          <input

            type="text"

            value={intentId}

            onChange={(e) => setIntentId(e.target.value)}

            placeholder="defaults to generated script_id"

          />

        </label>



        <label>

          Intent name (optional)

          <input

            type="text"

            value={intentName}

            onChange={(e) => setIntentName(e.target.value)}

            placeholder="defaults to script filename"

          />

        </label>



        <label>

          Category

          <input type="text" value={category} onChange={(e) => setCategory(e.target.value)} />

        </label>



        <label>

          Subcategory

          <input type="text" value={subcategory} onChange={(e) => setSubcategory(e.target.value)} />

        </label>



        <label>

          Intent description

          <input type="text" value={intentDesc} onChange={(e) => setIntentDesc(e.target.value)} />

        </label>



        <button

          type="submit"

          disabled={submitting || !team.trim() || !scriptFile || hasInvalidParamNames}

        >

          {submitting ? "Submitting…" : "Onboard script"}

        </button>

      </form>



      {created ? (

        <div className="onboard-result">

          <p>

            Created <strong>{created.script_id}</strong> / <strong>{created.version}</strong>

          </p>

          <p>

            Intent: <code>{created.intent_id}</code> ({created.intent_name})

          </p>

          <p>

            Artifacts: <code>{created.artifact_dir}</code>

          </p>

          <button

            type="button"

            className="onboard-secondary-btn"

            onClick={handleIntentUpsert}

            disabled={submitting || !intentId.trim() || !intentName.trim()}

          >

            {submitting ? "Saving…" : "Create/update intent on this script"}

          </button>

        </div>

      ) : null}

    </section>

  );

}

