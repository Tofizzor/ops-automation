const PARAM_TYPES = ["string", "int", "float", "bool"];
const DISPLAY_TYPES = ["text", "select", "number"];

export const EMPTY_PARAM = {
  param_name: "",
  param_type: "string",
  param_display_name: "",
  param_display_type: "text",
  param_mandatory: false,
  param_placeholder: "",
  param_default: "",
  param_desc: "",
  param_regex: "",
  param_choices: "",
  positional: false,
};

function splitChoices(raw) {
  if (!raw || typeof raw !== "string") return undefined;
  const items = raw
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);
  return items.length ? items : undefined;
}

/** Build the JSON payload the onboarding API expects for config generation. */
export function buildIntentConfigPayload(parameters, intentId) {
  const paramsMap = {};
  const formParameters = [];
  const positionalParams = [];

  for (const row of parameters) {
    const name = row.param_name?.trim();
    if (!name) continue;

    formParameters.push(name);
    if (row.positional) {
      positionalParams.push(name);
    }

    const entry = {
      param_name: name,
      param_type: row.param_type || "string",
      param_display_name: row.param_display_name?.trim() || name,
      param_display_type: row.param_display_type || "text",
      param_mandatory: Boolean(row.param_mandatory),
      positional: Boolean(row.positional),
    };

    if (row.param_placeholder?.trim()) {
      entry.param_placeholder = row.param_placeholder.trim();
    }
    if (row.param_desc?.trim()) {
      entry.param_desc = row.param_desc.trim();
    }
    if (row.param_regex?.trim()) {
      entry.param_regex = row.param_regex.trim();
    }

    const defaultValue = row.param_default;
    if (defaultValue !== undefined && defaultValue !== null && String(defaultValue).trim() !== "") {
      if (row.param_type === "int") {
        entry.param_default = parseInt(defaultValue, 10);
      } else if (row.param_type === "float") {
        entry.param_default = parseFloat(defaultValue);
      } else if (row.param_type === "bool") {
        const lowered = String(defaultValue).trim().toLowerCase();
        entry.param_default = ["true", "1", "yes", "on"].includes(lowered);
      } else {
        entry.param_default = String(defaultValue);
      }
    }

    const choices = splitChoices(row.param_choices);
    if (choices) {
      entry.param_choices = choices;
    }

    paramsMap[name] = entry;
  }

  const payload = {
    positional_params: positionalParams,
    parameters: paramsMap,
    form_parameters: formParameters,
    param_env_defaults: { dev: {}, uat: {}, prod: {} },
  };

  const trimmedIntentId = intentId?.trim();
  if (trimmedIntentId) {
    payload.intent_id = trimmedIntentId;
  }

  return payload;
}

export default function ParamConfigEditor({ parameters, onChange }) {
  function updateRow(index, field, value) {
    onChange(
      parameters.map((row, i) => (i === index ? { ...row, [field]: value } : row))
    );
  }

  function removeRow(index) {
    onChange(parameters.filter((_, i) => i !== index));
  }

  function addRow() {
    onChange([...parameters, { ...EMPTY_PARAM }]);
  }

  return (
    <fieldset className="param-config-editor">
      <legend>Run parameters</legend>
      <p className="onboard-subtitle">
        Define the fields users fill in when running this script. The platform generates{" "}
        <code>config.yaml</code> from these settings.
      </p>

      {parameters.length === 0 ? (
        <p className="teams-muted">No parameters — users can run the script without a form.</p>
      ) : null}

      {parameters.map((row, index) => (
        <div key={index} className="param-config-row">
          <div className="param-config-row-header">
            <strong>Parameter {index + 1}</strong>
            <button type="button" className="onboard-secondary-btn" onClick={() => removeRow(index)}>
              Remove
            </button>
          </div>

          <label>
            Internal name (CLI key)
            <input
              type="text"
              value={row.param_name}
              onChange={(e) => updateRow(index, "param_name", e.target.value)}
              placeholder="e.g. name"
              required={parameters.length > 0}
            />
          </label>

          <label>
            Display label
            <input
              type="text"
              value={row.param_display_name}
              onChange={(e) => updateRow(index, "param_display_name", e.target.value)}
              placeholder="Shown in the run form"
            />
          </label>

          <label>
            Value type
            <select
              value={row.param_type}
              onChange={(e) => updateRow(index, "param_type", e.target.value)}
            >
              {PARAM_TYPES.map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </select>
          </label>

          <label>
            Form control
            <select
              value={row.param_display_type}
              onChange={(e) => updateRow(index, "param_display_type", e.target.value)}
            >
              {DISPLAY_TYPES.map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </select>
          </label>

          <label className="param-config-checkbox">
            <input
              type="checkbox"
              checked={row.param_mandatory}
              onChange={(e) => updateRow(index, "param_mandatory", e.target.checked)}
            />
            Required
          </label>

          <label className="param-config-checkbox">
            <input
              type="checkbox"
              checked={row.positional}
              onChange={(e) => updateRow(index, "positional", e.target.checked)}
            />
            Positional CLI argument (order matters)
          </label>

          <label>
            Placeholder
            <input
              type="text"
              value={row.param_placeholder}
              onChange={(e) => updateRow(index, "param_placeholder", e.target.value)}
            />
          </label>

          <label>
            Default value
            <input
              type="text"
              value={row.param_default ?? ""}
              onChange={(e) => updateRow(index, "param_default", e.target.value)}
            />
          </label>

          <label>
            Description
            <input
              type="text"
              value={row.param_desc}
              onChange={(e) => updateRow(index, "param_desc", e.target.value)}
            />
          </label>

          <label>
            Validation regex (optional)
            <input
              type="text"
              value={row.param_regex}
              onChange={(e) => updateRow(index, "param_regex", e.target.value)}
              placeholder="e.g. ^[a-zA-Z]+$"
              spellCheck={false}
            />
          </label>

          {(row.param_display_type === "select" || row.param_choices) && (
            <label>
              Choices (comma-separated)
              <input
                type="text"
                value={row.param_choices}
                onChange={(e) => updateRow(index, "param_choices", e.target.value)}
                placeholder="friendly, formal, casual"
              />
            </label>
          )}
        </div>
      ))}

      <button type="button" className="onboard-secondary-btn" onClick={addRow}>
        Add parameter
      </button>
    </fieldset>
  );
}
