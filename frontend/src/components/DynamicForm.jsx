import { useEffect, useState } from "react";

function initialValues(parameters) {
  const values = {};
  for (const param of parameters ?? []) {
    values[param.param_name] =
      param.param_default !== undefined && param.param_default !== null
        ? String(param.param_default)
        : "";
  }
  return values;
}

function validateClient(parameters, values) {
  const errors = {};
  for (const param of parameters ?? []) {
    const name = param.param_name;
    const raw = values[name];
    const empty = raw === undefined || raw === null || String(raw).trim() === "";

    if (param.param_mandatory && empty) {
      errors[name] = "This field is required";
      continue;
    }

    if (empty) continue;

    const value = String(raw);

    if (param.param_max_length != null && value.length > param.param_max_length) {
      errors[name] = `Must be at most ${param.param_max_length} characters`;
      continue;
    }

    if (param.param_regex) {
      try {
        const re = new RegExp(param.param_regex);
        if (!re.test(value)) {
          errors[name] = "Value does not match the required pattern";
        }
      } catch {
        // Ignore invalid server-side regex on the client.
      }
    }

    if (param.param_choices?.length && !param.param_choices.includes(value)) {
      errors[name] = `Must be one of: ${param.param_choices.join(", ")}`;
    }
  }
  return errors;
}

/**
 * DynamicForm — renders inputs from YAML parameter definitions and submits
 * validated values to the parent for action_execute.
 */
export default function DynamicForm({ parameters = [], onSubmit, disabled, serverError }) {
  const [values, setValues] = useState(() => initialValues(parameters));
  const [errors, setErrors] = useState({});

  useEffect(() => {
    setValues(initialValues(parameters));
    setErrors({});
  }, [parameters]);

  function handleChange(name, nextValue) {
    setValues((prev) => ({ ...prev, [name]: nextValue }));
    setErrors((prev) => {
      if (!prev[name]) return prev;
      const next = { ...prev };
      delete next[name];
      return next;
    });
  }

  function handleSubmit(event) {
    event.preventDefault();
    const nextErrors = validateClient(parameters, values);
    setErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0) return;

    const payload = {};
    for (const param of parameters) {
      const raw = values[param.param_name];
      if (raw === undefined || raw === null || String(raw).trim() === "") {
        if (!param.param_mandatory) continue;
      }
      payload[param.param_name] = raw;
    }
    onSubmit(payload);
  }

  if (!parameters.length) {
    return (
      <form className="dynamic-form" onSubmit={handleSubmit}>
        <p className="form-empty">No parameters for this intent.</p>
        <button type="submit" disabled={disabled}>
          {disabled ? "Running…" : "Execute"}
        </button>
      </form>
    );
  }

  return (
    <form className="dynamic-form form" onSubmit={handleSubmit}>
      {parameters.map((param) => {
        const name = param.param_name;
        const label = param.param_display_name || name;
        const fieldError = errors[name];

        return (
          <label key={name} className={fieldError ? "field-error" : undefined}>
            {label}
            {param.param_mandatory ? " *" : ""}
            {param.param_desc ? (
              <span className="field-desc">{param.param_desc}</span>
            ) : null}

            {param.param_display_type === "select" || param.param_choices?.length ? (
              <select
                value={values[name] ?? ""}
                onChange={(e) => handleChange(name, e.target.value)}
                disabled={disabled}
              >
                {!param.param_mandatory && <option value="">—</option>}
                {(param.param_choices ?? []).map((choice) => (
                  <option key={choice} value={choice}>
                    {choice}
                  </option>
                ))}
              </select>
            ) : (
              <input
                type={param.param_display_type === "number" ? "number" : "text"}
                value={values[name] ?? ""}
                placeholder={param.param_placeholder || ""}
                onChange={(e) => handleChange(name, e.target.value)}
                disabled={disabled}
                spellCheck={false}
              />
            )}

            {fieldError ? <span className="field-error-msg">{fieldError}</span> : null}
          </label>
        );
      })}

      {serverError ? (
        <p className="form-server-error" role="alert">
          {serverError}
        </p>
      ) : null}

      <button type="submit" disabled={disabled}>
        {disabled ? "Running…" : "Execute"}
      </button>
    </form>
  );
}
