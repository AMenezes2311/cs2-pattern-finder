import { useState, useEffect } from "react";
import axios from "axios";
import { API_BASE_URL } from "./config";
import "./App.css";

const knives = {
  "Bayonet Knife": 500,
  "Bowie Knife": 514,
  "Butterfly Knife": 515,
  "Flip Knife": 505,
  "Gut Knife": 506,
  "Hunutsman Knife": 509,
  Karambit: 507,
  "M9 Bayonet": 508,
  "Nomad Knife": 521,
  "Shadow Daggers": 516,
  "Stiletto Knife": 522,
  "Talon Knife": 523,
};

const finishes = {
  "Doppler (Phase 1)": 418,
  "Doppler (Phase 2)": 419,
  "Doppler (Phase 3)": 420,
  "Doppler (Phase 4)": 421,
  "Doppler (Ruby)": 415,
  "Doppler (Black Pearl)": 617,
  "Doppler (Sapphire)": 619,
  "Gamma Doppler (Emerald)": 568,
  "Gamma Doppler (Phase 1)": 569,
  "Gamma Doppler (Phase 2)": 570,
  "Gamma Doppler (Phase 3)": 571,
  "Gamma Doppler (Phase 4)": 572,
};

const tiers = [
  { label: "Tier 1", value: "tier1" },
  { label: "Tier 2", value: "tier2" },
  { label: "Tier 3", value: "tier3" },
  { label: "Tier 4", value: "tier4" },
];

function App() {
  const [knife, setKnife] = useState("");
  const [finish, setFinish] = useState("");
  const [tier, setTier] = useState("");
  const [patterns, setPatterns] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [noResults, setNoResults] = useState(false);
  const [hasSearched, setHasSearched] = useState(false);
  const [flippedItems, setFlippedItems] = useState(new Set());

  // New modal states
  const [modalStep, setModalStep] = useState(1);
  const [userApiKey, setUserApiKey] = useState("");
  const [apiKeyError, setApiKeyError] = useState("");

  useEffect(() => {
    // Show modal step 1 on load
    setModalStep(1);
  }, []);

  const handleCloseApiKeyModal = () => {
    if (!userApiKey.trim()) {
      setApiKeyError("API key is required.");
      return;
    }
    setApiKeyError("");
    setModalStep(0); // close modal
    // You can also store/use the API key here if needed
  };

  const toggleFlip = (itemId) => {
    setFlippedItems(prev => {
      const newSet = new Set(prev);
      if (newSet.has(itemId)) {
        newSet.delete(itemId);
      } else {
        newSet.add(itemId);
      }
      return newSet;
    });
  };

  const fetchPatterns = async () => {
    if (!knife || !finish || !tier) {
      setError("Please select all fields before searching.");
      return;
    }

    setHasSearched(true);
    setLoading(true);
    setError(null);
    setNoResults(false);
    setPatterns([]);
    setFlippedItems(new Set()); // Reset flip states when new search

    try {
      const maxFloat = 0.07; // Same as backend default

      const { data } = await axios.get(
        `${API_BASE_URL}/generate-available-patterns`,
        {
          params: {
            def_index: knives[knife],
            paint_index: finishes[finish],
            tier,
            max_float: maxFloat,
            api_key: userApiKey.trim(), // pass user key directly
          },
        }
      );

      if (!data.patterns || data.patterns.length === 0) {
        setNoResults(true);
      } else {
        setPatterns(data.patterns);
      }
    } catch (err) {
      if (err.response?.status === 404) {
        console.error("Skin missing in database");
        setNoResults(true);
      } else {
        console.error(err.response?.status || err.message);
        setError("Failed to fetch patterns.");
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-gray-900 text-gray-100 p-6 flex flex-col items-center">
      {/* Modal Step 1 */}
      {modalStep === 1 && (
        <div className="fixed inset-0 flex items-center justify-center bg-black bg-opacity-70 z-50">
          <div className="bg-gray-800 rounded-lg p-8 max-w-md w-full text-center shadow-lg">
            <h2 className="text-2xl font-bold mb-4 text-indigo-400">
              Welcome to CS2 Pattern Finder!
            </h2>
            <p className="mb-4 text-gray-300">
              Select a knife, finish, and tier to find available pattern seeds
              with listings.
            </p>
            <p className="mb-6 text-yellow-400 font-semibold">
              Please note: CSFloat has strict limits on API usage. Be mindful
              not to make too many requests in a short period. If you get timed
              out, simply wait a moment before trying again.
            </p>
            <button
              onClick={() => setModalStep(2)}
              className="bg-indigo-600 hover:bg-indigo-700 text-white font-semibold py-2 px-4 rounded"
            >
              Next
            </button>
          </div>
        </div>
      )}

      {/* Modal Step 2: API key input */}
      {modalStep === 2 && (
        <div className="fixed inset-0 flex items-center justify-center bg-black bg-opacity-70 z-50">
          <div className="bg-gray-800 rounded-lg p-8 max-w-md w-full text-center shadow-lg">
            <h2 className="text-2xl font-bold mb-4 text-indigo-400">
              Add Your API Key
            </h2>
            <p className="mb-4 text-gray-300 text-left">
              Enter your CSFloat API key below. This key will only be used to
              make authorized requests.
            </p>
            <ol className="text-gray-300 text-left list-decimal list-inside mb-6 space-y-2 max-h-96 overflow-auto">
              <li>
                Go to the{" "}
                <a
                  href="https://csfloat.com/profile"
                  target="_blank"
                  rel="noreferrer"
                  className="text-indigo-400 underline"
                >
                  CSFloat developers page
                </a>{" "}
                and get your API key under the "Developers" tab.
              </li>
              <li>Create a new key and copy it.</li>
              <li>Paste it in the box below.</li>
            </ol>
            <input
              type="text"
              placeholder="Enter your API key here"
              className={`w-full p-3 mb-2 rounded-md bg-gray-700 text-gray-100 border ${apiKeyError ? "border-red-500" : "border-gray-600"
                } focus:outline-none focus:ring-2 focus:ring-indigo-500`}
              value={userApiKey}
              onChange={(e) => {
                setUserApiKey(e.target.value);
                if (e.target.value.trim()) setApiKeyError("");
              }}
              spellCheck={false}
              autoComplete="off"
            />
            {apiKeyError && (
              <p className="text-red-500 text-sm mb-4">{apiKeyError}</p>
            )}
            <button
              onClick={handleCloseApiKeyModal}
              className="bg-indigo-600 hover:bg-indigo-700 text-white font-semibold py-2 px-4 rounded"
            >
              Continue
            </button>
          </div>
        </div>
      )}

      {/* Main UI */}
      <div className="max-w-3xl w-full">
        <h1 className="text-4xl font-extrabold mb-6 text-indigo-400 drop-shadow-lg">
          CS2 Pattern Finder
        </h1>

        <div className="bg-gray-800 rounded-lg p-6 shadow-lg space-y-4">
          <div className="flex flex-col sm:flex-row sm:space-x-4 space-y-4 sm:space-y-0">
            <select
              value={knife}
              onChange={(e) => setKnife(e.target.value)}
              className="flex-1 bg-gray-700 text-gray-400 p-3 rounded-md border border-gray-600 focus:outline-none focus:ring-2 focus:ring-indigo-500"
            >
              <option value="" disabled hidden>
                Knife type
              </option>
              {Object.keys(knives).map((k) => (
                <option key={k} value={k} className="bg-gray-700 text-gray-200">
                  {k}
                </option>
              ))}
            </select>

            <select
              value={finish}
              onChange={(e) => setFinish(e.target.value)}
              className="flex-1 bg-gray-700 text-gray-400 p-3 rounded-md border border-gray-600 focus:outline-none focus:ring-2 focus:ring-indigo-500"
            >
              <option value="" disabled hidden>
                Finish
              </option>
              {Object.keys(finishes).map((f) => (
                <option key={f} value={f} className="bg-gray-700 text-gray-200">
                  {f}
                </option>
              ))}
            </select>

            <select
              value={tier}
              onChange={(e) => setTier(e.target.value)}
              className="flex-1 bg-gray-700 text-gray-400 p-3 rounded-md border border-gray-600 focus:outline-none focus:ring-2 focus:ring-indigo-500"
            >
              <option value="" disabled hidden>
                Tier
              </option>
              {tiers.map(({ label, value }) => (
                <option
                  key={value}
                  value={value}
                  className="bg-gray-700 text-gray-200"
                >
                  {label}
                </option>
              ))}
            </select>
          </div>

          <button
            onClick={fetchPatterns}
            disabled={loading}
            className="w-full sm:w-auto bg-indigo-600 hover:bg-indigo-700 disabled:bg-indigo-400 text-white font-semibold py-3 px-6 rounded-md transition-colors"
          >
            {loading ? "Loading…" : "Find Available Patterns"}
          </button>

          {error && (
            <p className="text-red-500 font-semibold mt-2 text-center">
              {error}
            </p>
          )}
        </div>

        <div className="mt-8 space-y-8">
          {noResults && (
            <p className="text-yellow-400 font-semibold text-center text-lg">
              Sorry, this knife/finish/tier combination does not exist.
            </p>
          )}

          {!loading && hasSearched && !noResults && patterns.length === 0 && (
            <p className="text-gray-400 text-center">
              Combination missing in database.
            </p>
          )}

          {patterns.map((pattern) => (
            <div
              key={pattern.seed}
              className="bg-gray-800 rounded-lg p-6 shadow-md border border-gray-700"
            >
              <h2 className="text-xl font-semibold text-indigo-300 mb-3">
                Pattern Seed: {pattern.seed}
              </h2>
              <a
                href={pattern.queryUrl}
                target="_blank"
                rel="noreferrer"
                className="text-indigo-400 underline hover:text-indigo-600"
              >
                View pattern on CSFloat
              </a>

              <div className="mt-4 space-y-4">
                {pattern.listings.map((item) => (
                  <div
                    key={item.id}
                    className="bg-gray-700 p-4 rounded-md border border-gray-600"
                  >
                    <p>
                      <strong>Name:</strong>{" "}
                      <span className="text-indigo-200">
                        {item.item.market_hash_name}
                      </span>
                    </p>
                    <p>
                      <strong>Description:</strong>{" "}
                      <span className="text-gray-300">{item.description}</span>
                    </p>
                    <p>
                      <strong>Float:</strong>{" "}
                      <span>{item.item.float_value.toFixed(6)}</span>
                    </p>
                    <p>
                      <strong>Price:</strong>{" "}
                      <span>{(item.price / 100).toFixed(2)} USD</span>
                    </p>
                    <p>
                      <strong>Overpay:</strong>{" "}
                      <span>
                        {item.price - item.reference.base_price > 0 ? `${((item.price - item.reference.base_price) / 100).toFixed(2)} USD` : 'Market price'}
                      </span>
                    </p>
                    <p>
                      <a
                        href={"https://csfloat.com/item/" + item.id}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-block mt-2 text-indigo-400 underline hover:text-indigo-600"
                      >
                        View skin on CSFloat
                      </a>
                    </p>
                    <p>
                      <a
                        href={item.item.inspect_link}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-block mt-2 text-indigo-400 underline hover:text-indigo-600"
                      >
                        Inspect in game
                      </a>
                    </p>
                    <div className="image-section">
                      <div className="flip-container">
                        <div className={`flip-card ${flippedItems.has(item.id) ? 'flipped' : ''}`}>
                          {/* Front side (playside) */}
                          <div className="flip-card-front">
                            <img
                              src={
                                "https://s.csfloat.com/m/" +
                                item.item.cs2_screenshot_id +
                                "/playside.png"
                              }
                              alt="Playside"
                              className="flip-image"
                            />
                          </div>

                          {/* Back side (backside) */}
                          <div className="flip-card-back">
                            <img
                              src={
                                "https://s.csfloat.com/m/" +
                                item.item.cs2_screenshot_id +
                                "/backside.png"
                              }
                              alt="Backside"
                              className="flip-image"
                            />
                          </div>
                        </div>
                        {/* Invisible placeholder to maintain height */}
                        <img
                          src={
                            "https://s.csfloat.com/m/" +
                            item.item.cs2_screenshot_id +
                            "/playside.png"
                          }
                          alt=""
                          className="flip-placeholder"
                        />
                        {/* Label showing current side */}
                        <p className="side-label">
                          {flippedItems.has(item.id) ? "Backside" : "Frontside"}
                        </p>
                      </div>

                      {/* Button to toggle flip */}
                      <button
                        onClick={() => toggleFlip(item.id)}
                        className="flip-button"
                      >
                        🔄 Flip
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

export default App;
