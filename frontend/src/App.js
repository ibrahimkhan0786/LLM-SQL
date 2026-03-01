import React, { useState } from "react";
import "./App.css";

const API_KEY = process.env.REACT_APP_API_KEY;

function App() {
  const [query, setQuery] = useState("");
  const [sqlQuery, setSqlQuery] = useState("");
  const [results, setResults] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState("");

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (!query.trim()) return;

    setIsLoading(true);
    setError("");
    setSqlQuery("");
    setResults([]);

    try {
      const response = await fetch("http://127.0.0.1:8000/query", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-API-Key": API_KEY,
        },
        body: JSON.stringify({ query }),
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.detail || "Something went wrong");
      }

      const data = await response.json();
      setSqlQuery(data.sql_query);
      setResults(data.results);
    } catch (err) {
      setError(err.message);
    } finally {
      setIsLoading(false);
    }
  };

  const renderTable = () => {
    if (results.length === 0) return <p>No results found.</p>;

    const headers = Object.keys(results[0]);

    return (
      <div className="table-container">
        <table>
          <thead>
            <tr>
              {headers.map((header) => (
                <th key={header}>{header}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {results.map((row, index) => (
              <tr key={index}>
                {headers.map((header) => (
                  <td key={header}>{row[header]}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    );
  };

  return (
    <div className="app-wrapper">
      <div className="chat-card">
        <h1>🤖 LLM SQL Chatbot</h1>
        <p className="subtitle">
          Ask natural language questions about your database
        </p>

        <form onSubmit={handleSubmit} className="input-section">
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="e.g., Show all customers from Delhi"
            disabled={isLoading}
          />
          <button type="submit" disabled={isLoading}>
            {isLoading ? "Thinking..." : "Ask"}
          </button>
        </form>

        {error && <div className="error-box">⚠ {error}</div>}

        {sqlQuery && (
          <div className="result-box">
            <h3>Generated SQL</h3>
            <pre>
              <code>{sqlQuery}</code>
            </pre>
          </div>
        )}

        {results.length > 0 && (
          <div className="result-box">
            <h3>Query Results</h3>
            {renderTable()}
          </div>
        )}
      </div>
    </div>
  );
}

export default App;