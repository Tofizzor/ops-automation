import { useEffect, useRef, useState } from "react";

/**
 * Catalog — requests the intent menu over WebSocket on mount and renders
 * categories → subcategories → intents. Selecting an intent notifies the
 * parent via onSelect(intentId, intentMeta).
 */
export default function Catalog({ send, subscribe, status, selectedIntentId, onSelect }) {
  const [categories, setCategories] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const pendingRequestRef = useRef(null);

  useEffect(() => {
    return subscribe((msg) => {
      if (!msg?.type) return;

      if (msg.type === "menu_data" && msg.request_id === pendingRequestRef.current) {
        setCategories(msg.payload?.categories ?? []);
        setLoading(false);
        setError(null);

        const first = findFirstIntent(msg.payload?.categories ?? []);
        if (first && !selectedIntentId) {
          onSelect(first.intent_id, first);
        }
      } else if (msg.type === "error" && msg.request_id === pendingRequestRef.current) {
        setError(msg.payload?.message ?? "Failed to load catalog");
        setLoading(false);
      }
    });
  }, [subscribe, onSelect, selectedIntentId]);

  useEffect(() => {
    if (status !== "connected") return;
    setLoading(true);
    setError(null);
    pendingRequestRef.current = send("menu_request", {});
  }, [send, status]);

  if (status !== "connected") {
    return (
      <section className="card catalog">
        <h2>Catalog</h2>
        <p className="catalog-status">
          {status === "reconnecting" ? "Reconnecting…" : "Connecting…"}
        </p>
      </section>
    );
  }

  if (loading) {
    return (
      <section className="card catalog">
        <h2>Catalog</h2>
        <p className="catalog-status">Loading intents…</p>
      </section>
    );
  }

  if (error) {
    return (
      <section className="card catalog catalog-error" role="alert">
        <h2>Catalog</h2>
        <p>{error}</p>
      </section>
    );
  }

  if (categories.length === 0) {
    return (
      <section className="card catalog">
        <h2>Catalog</h2>
        <p className="catalog-status">No intents available.</p>
      </section>
    );
  }

  return (
    <section className="card catalog">
      <h2>Catalog</h2>
      {categories.map((cat) => (
        <div key={cat.category} className="catalog-category">
          <h3>{cat.category}</h3>
          {(cat.subcategories ?? []).map((sub) => (
            <div key={`${cat.category}-${sub.subcategory}`} className="catalog-subcategory">
              <h4>{sub.subcategory}</h4>
              <ul className="catalog-intents">
                {(sub.intents ?? []).map((intent) => (
                  <li key={intent.intent_id}>
                    <button
                      type="button"
                      className={`catalog-intent${
                        selectedIntentId === intent.intent_id ? " catalog-intent-selected" : ""
                      }`}
                      onClick={() => onSelect(intent.intent_id, intent)}
                    >
                      <span className="catalog-intent-name">{intent.intent_name}</span>
                      {intent.intent_desc && (
                        <span className="catalog-intent-desc">{intent.intent_desc}</span>
                      )}
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      ))}
    </section>
  );
}

function findFirstIntent(categories) {
  for (const cat of categories) {
    for (const sub of cat.subcategories ?? []) {
      const intent = (sub.intents ?? [])[0];
      if (intent) return intent;
    }
  }
  return null;
}
