import { useState, useRef, useEffect } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { Send, Bot, User, Settings, Sparkles, CheckSquare, AlertTriangle, Mail, Mic } from 'lucide-react';
import './index.css';

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000').replace(/\/$/, '');

function App() {
  const [userId, setUserId] = useState('');
  const [showSetup, setShowSetup] = useState(true);
  const [messages, setMessages] = useState([]);
  const [inputMessage, setInputMessage] = useState('');
  const [isLoading, setIsLoading] = useState(false);

  // Data for dropdowns
  const [students, setStudents] = useState([]);
  const [supervisors, setSupervisors] = useState([]);
  const [teams, setTeams] = useState([]);

  const messagesEndRef = useRef(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  useEffect(() => {
    if (!showSetup) {
      fetch(`${API_BASE_URL}/api/students`)
        .then(res => res.json())
        .then(data => setStudents(data.error ? [] : data))
        .catch(err => console.error("Error fetching students:", err));

      fetch(`${API_BASE_URL}/api/supervisors`)
        .then(res => res.json())
        .then(data => setSupervisors(data.error ? [] : data))
        .catch(err => console.error("Error fetching supervisors:", err));

      fetch(`${API_BASE_URL}/api/teams`)
        .then(res => res.json())
        .then(data => setTeams(data.error ? [] : data))
        .catch(err => console.error("Error fetching teams:", err));
    }
  }, [showSetup]);

  const handleSetupSubmit = (e) => {
    e.preventDefault();
    if (userId.trim()) {
      setShowSetup(false);
      setMessages([
        {
          id: Date.now(),
          role: 'assistant',
          content: `Hello ${userId}! I am Deva 2.0 (Agent OS). I can manage entities dynamically and draft emails structured just for you. How can I assist you today?`,
          action: null,
          payload: null
        }
      ]);
    }
  };

  const parseBotResponse = (text) => {
    const actionRegex = /\[ACTION:\s*([A-Z_]+)\]/i;
    let action = null;
    let payload = null;
    let cleanText = text;

    const actionMatch = text.match(actionRegex);
    if (actionMatch) {
      action = actionMatch[1];

      const payloadStartIdx = text.indexOf('payload:', actionMatch.index);
      if (payloadStartIdx !== -1) {
        const jsonStartIdx = text.indexOf('{', payloadStartIdx);
        if (jsonStartIdx !== -1) {
          let openBrackets = 0;
          let jsonEndIdx = -1;
          for (let i = jsonStartIdx; i < text.length; i++) {
            if (text[i] === '{') openBrackets++;
            if (text[i] === '}') {
              openBrackets--;
              if (openBrackets === 0) {
                jsonEndIdx = i;
                break;
              }
            }
          }
          if (jsonEndIdx !== -1) {
            const rawJson = text.substring(jsonStartIdx, jsonEndIdx + 1);
            try {
              payload = JSON.parse(rawJson);
            } catch (e) {
              console.error("Failed to parse action payload:", e);
            }
          }
        }
      }

      if (payloadStartIdx !== -1) {
        cleanText = text.substring(0, actionMatch.index).trim();
      } else {
        cleanText = text.replace(actionMatch[0], '').trim();
      }
    }

    return { cleanText, action, payload };
  };

  const handleSendMessage = async (eOrText, silent = false) => {
    let textToSend;
    if (typeof eOrText === 'string') {
      textToSend = eOrText;
    } else {
      eOrText.preventDefault();
      textToSend = inputMessage.trim();
    }

    if (!textToSend || isLoading) return;

    if (typeof eOrText !== 'string') {
      setInputMessage('');
    }

    if (!silent) {
      setMessages(prev => [...prev, {
        id: Date.now(),
        role: 'user',
        content: textToSend,
        action: null,
        payload: null
      }]);
    }

    setIsLoading(true);

    try {
      const response = await fetch(`${API_BASE_URL}/chat`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          user_id: userId,
          message: textToSend
        }),
      });

      const data = await response.json();
      const { cleanText, action, payload } = parseBotResponse(data.response);

      setMessages(prev => [...prev, {
        id: Date.now() + 1,
        role: 'assistant',
        content: cleanText,
        action: action,
        payload: payload
      }]);
    } catch (error) {
      console.error('Error sending message:', error);
      setMessages(prev => [...prev, {
        id: Date.now() + 1,
        role: 'assistant',
        content: `❌ Connection Error: Ensure the backend is reachable at ${API_BASE_URL}.\n\nDetail: ${error.message}`,
        action: 'ERROR_STATE',
        payload: { type: 'CONNECTION_ERROR', message: error.message }
      }]);
    } finally {
      setIsLoading(false);
    }
  };

  // Direct backend tool execution for forms
  const executeBackendTool = async (endpoint, data, messageId, successMessage) => {
    setIsLoading(true);
    try {
      const response = await fetch(`${API_BASE_URL}${endpoint}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(data),
      });

      const result = await response.json();

      if (result.error) {
        setMessages(prev => [...prev, {
          id: Date.now() + 2,
          role: 'assistant',
          content: `❌ Action Failed: ${result.error}`,
          action: null
        }]);
        handleSendMessage(`(System Alert: Action at ${endpoint} FAILED with error: ${result.error}. Ask the user for correct details or abort.)`, true);
      } else {
        const finalMsg = result.message || successMessage || "Action completed securely.";
        setMessages(prev => [...prev, {
          id: Date.now() + 2,
          role: 'assistant',
          content: `✅ ${finalMsg}`,
          action: null
        }]);
        handleSendMessage(`(System Alert: Action at ${endpoint} completed successfully with response: ${JSON.stringify(result)}. Do not output anything unless needed, just acknowledge internally.)`, true);
      }

      setMessages(prev => prev.map(m => m.id === messageId ? { ...m, action: null } : m));
    } catch (err) {
      setMessages(prev => [...prev, {
        id: Date.now() + 2,
        role: 'assistant',
        content: `❌ Failed to execute tool locally: ${err.message}`,
        action: null
      }]);
      handleSendMessage(`(System Alert: Action at ${endpoint} FAILED with network error: ${err.message}.)`, true);
    } finally {
      setIsLoading(false);
    }
  };

  // ----------------------------------------------------
  // UNIVERSAL ACTION DISPATCHER
  // ----------------------------------------------------
  const ActionDispatcher = ({ action, payload, messageId }) => {
    const [selectedIds, setSelectedIds] = useState([]);
    const [formData, setFormData] = useState({});

    if (!action) return null;

    if (action === 'ERROR_STATE') {
      return (
        <div className="action-ui error-state" style={{ borderLeftColor: '#f39c12', backgroundColor: '#fff3cd' }}>
          <h4><AlertTriangle size={16} /> System Alert</h4>
          <p>{payload?.message || "An unexpected issue occurred."}</p>
        </div>
      );
    }

    if (action === 'CONFIRM_ACTION' || action === 'CONFIRM_DELETE') {
      return (
        <div className="action-ui delete-confirm" style={{ borderLeftColor: '#e74c3c' }}>
          <h4 style={{ color: '#e74c3c' }}>Confirm Action?</h4>
          <p style={{ fontSize: '0.9rem', marginBottom: '15px' }}>{payload?.message || "Please double-check before proceeding."}</p>
          <div style={{ display: 'flex', gap: '10px' }}>
            <button
              onClick={() => {
                handleSendMessage("Yes, confirmed.");
                setMessages(prev => prev.map(m => m.id === messageId ? { ...m, action: null } : m));
              }}
              style={{ backgroundColor: '#e74c3c', color: 'white', padding: '8px 16px', borderRadius: '6px', border: 'none', cursor: 'pointer', flex: 1 }}
            >
              Yes, Proceed
            </button>
            <button
              onClick={() => {
                handleSendMessage("No, cancel action.");
                setMessages(prev => prev.map(m => m.id === messageId ? { ...m, action: null } : m));
              }}
              style={{ backgroundColor: '#333', color: 'white', padding: '8px 16px', borderRadius: '6px', border: 'none', cursor: 'pointer', flex: 1 }}
            >
              No, Cancel
            </button>
          </div>
        </div>
      );
    }

    if (action === 'FORM_WIZARD' && payload?.steps) {
      const handleSubmit = (e) => {
        e.preventDefault();

        if (payload.endpoint) {
          executeBackendTool(payload.endpoint, formData, messageId, `Form "${payload.title}" processed.`);
        } else {
          // Bypassing native execution; return JSON to LLM
          handleSendMessage(`I filled out the form. Here is the JSON data: ${JSON.stringify(formData)}`);
          setMessages(prev => prev.map(m => m.id === messageId ? { ...m, action: null } : m));
        }
      };

      const handleChange = (field, val) => {
        setFormData(prev => ({ ...prev, [field]: val }));
      };

      return (
        <div className="action-ui form-wizard" style={{ borderLeftColor: 'var(--accent-purple)' }}>
          <div style={{ display: 'flex', alignItems: 'center', marginBottom: '15px', gap: '8px' }}>
            <Sparkles size={18} color="var(--accent-purple)" />
            <h4 style={{ margin: 0 }}>{payload.title || "Dynamic Form"}</h4>
          </div>
          <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
            {payload.steps.map((step, idx) => (
              <div key={idx} style={{ display: 'flex', flexDirection: 'column' }}>
                <label style={{ fontSize: '0.85rem', marginBottom: '6px', fontWeight: 'bold', color: 'var(--text-secondary)' }}>
                  {step.field.replace(/_id$/i, '').replace(/_/g, ' ').toUpperCase()}
                </label>

                {step.type === 'text' && (
                  <input className="chat-input" required type="text" onChange={(e) => handleChange(step.field, e.target.value)} style={{ padding: '10px', marginBottom: '5px' }} />
                )}

                {step.type === 'textarea' && (
                  <textarea className="chat-input" required rows="3" onChange={(e) => handleChange(step.field, e.target.value)} style={{ padding: '10px', marginBottom: '5px', resize: 'vertical' }} />
                )}

                {(step.type === 'dropdown' || step.type === 'multi-select') && (
                  <select className="chat-input form-select" required multiple={step.type === 'multi-select'} onChange={(e) => {
                    const opts = Array.from(e.target.selectedOptions, option => option.value);
                    handleChange(step.field, step.type === 'multi-select' ? opts : opts[0]);
                  }} style={{ padding: '10px', marginBottom: '5px', WebkitAppearance: 'none', background: 'rgba(255, 255, 255, 0.05)', color: 'white' }}>
                    <option value="" style={{ color: 'black' }}>Select an option...</option>
                    {(step.source === '/api/supervisors' ? supervisors : (step.source === '/api/students' ? students : (step.source === '/api/teams' ? teams : (step.options || [])))).map((opt, oIdx) => (
                      <option key={oIdx} value={opt.id || opt.value || opt} style={{ color: 'black' }}>{opt.name || opt.label || opt}</option>
                    ))}
                  </select>
                )}

                {step.type === 'date' && (
                  <input className="chat-input" required type="date" onChange={(e) => handleChange(step.field, e.target.value)} style={{ padding: '10px', marginBottom: '5px' }} />
                )}
              </div>
            ))}
            <button type="submit" style={{ marginTop: '10px', padding: '10px', backgroundColor: 'var(--accent-blue)', color: 'white', border: 'none', borderRadius: '6px', cursor: 'pointer', fontWeight: 'bold' }}>
              Submit Data
            </button>
          </form>
        </div>
      );
    }

    if (action === 'EMAIL_COMPOSER' && payload) {
      const [emailData, setEmailData] = useState({
        recipients: (payload.recipients || []).join(', '),
        subject: payload.subject || '',
        body: payload.body || ''
      });

      const handleSendEmail = () => {
        executeBackendTool('/api/tools/send_email', emailData, messageId, "Email successfully queued for delivery.");
      };

      return (
        <div className="action-ui email-composer" style={{ borderLeftColor: 'var(--accent-blue)' }}>
          <h4 style={{ display: 'flex', alignItems: 'center', gap: '8px' }}><Mail size={16} /> Email Composer</h4>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', marginTop: '10px' }}>
            <input className="chat-input" value={emailData.recipients} onChange={e => setEmailData(prev => ({ ...prev, recipients: e.target.value }))} placeholder="Recipients (comma separated)" style={{ padding: '10px', marginBottom: '5px' }} />
            <input className="chat-input" value={emailData.subject} onChange={e => setEmailData(prev => ({ ...prev, subject: e.target.value }))} placeholder="Subject" style={{ padding: '10px', marginBottom: '5px' }} />
            <textarea className="chat-input" rows="6" value={emailData.body} onChange={e => setEmailData(prev => ({ ...prev, body: e.target.value }))} placeholder="Email body..." style={{ padding: '10px', marginBottom: '5px', fontFamily: 'inherit', resize: 'vertical' }} />

            <div style={{ display: 'flex', gap: '10px', marginTop: '5px' }}>
              <button onClick={handleSendEmail} style={{ backgroundColor: 'var(--accent-blue)', color: 'white', padding: '8px 16px', borderRadius: '6px', border: 'none', cursor: 'pointer', flex: 1 }}>Send Email</button>
              <button onClick={() => setMessages(prev => prev.map(m => m.id === messageId ? { ...m, action: null } : m))} style={{ backgroundColor: '#333', color: 'white', padding: '8px 16px', borderRadius: '6px', border: 'none', cursor: 'pointer', flex: 1 }}>Discard</button>
            </div>
          </div>
        </div>
      );
    }

    // Keep backwards compatibility for simple SELECT actions
    if (action === 'SELECT_STUDENTS' || action === 'SELECT_SUPERVISORS') {
      const list = action === 'SELECT_STUDENTS' ? students : supervisors;
      const label = action === 'SELECT_STUDENTS' ? 'Students' : 'Supervisors';

      const handleSelect = (id) => {
        setSelectedIds(prev => prev.includes(id) ? prev.filter(x => x !== id) : [...prev, id]);
      };

      const confirmSelection = () => {
        const selectedNames = list.filter(item => selectedIds.includes(item.id)).map(item => `${item.name} (${item.id})`);
        const msg = `I have selected the following ${label.toLowerCase()}: ${selectedNames.join(', ')}`;
        handleSendMessage(msg);
        setMessages(prev => prev.map(m => m.id === messageId ? { ...m, action: null } : m));
      };

      return (
        <div className="action-ui">
          <h4>Select {label}</h4>
          <div className="select-list">
            {list.length === 0 ? <p className="loading-text">Loading...</p> : list.map(item => (
              <div key={item.id} className={`select-item ${selectedIds.includes(item.id) ? 'selected' : ''}`} onClick={() => handleSelect(item.id)}>
                <input type="checkbox" checked={selectedIds.includes(item.id)} readOnly style={{ cursor: 'pointer' }} />
                <span>{item.name} <small style={{ opacity: 0.6, fontSize: '0.8rem' }}>({item.id})</small></span>
              </div>
            ))}
          </div>
          <button onClick={confirmSelection} disabled={selectedIds.length === 0} className="confirm-btn">
            <CheckSquare size={16} style={{ marginRight: '8px' }} /> Confirm
          </button>
        </div>
      );
    }

    if (action === 'SUGGESTIONS' && payload?.options) {
      return (
        <div className="action-ui suggestions" style={{ borderLeftColor: 'var(--accent-green, #2ecc71)', marginTop: '8px' }}>
          <p style={{ fontSize: '0.85rem', color: 'var(--text-secondary)', marginBottom: '8px' }}><Sparkles size={14} /> Suggested Actions:</p>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px' }}>
            {payload.options.map((opt, idx) => (
              <button
                key={idx}
                onClick={() => handleSendMessage(opt)}
                style={{ backgroundColor: 'var(--bg-gray-100)', border: '1px solid #ddd', borderRadius: '15px', padding: '6px 12px', fontSize: '0.85rem', cursor: 'pointer' }}
              >
                {opt}
              </button>
            ))}
          </div>
        </div>
      );
    }

    return null;
  };

  return (
    <>
      {showSetup && (
        <div className="modal-overlay">
          <div className="modal-content">
            <Sparkles size={40} color="var(--accent-purple)" style={{ marginBottom: 15 }} />
            <h2>Welcome to Deva OS</h2>
            <p>Please enter a Session ID to isolate your conversation history.</p>
            <form onSubmit={handleSetupSubmit}>
              <input
                type="text"
                placeholder="e.g. admin_01, supervisor_02"
                value={userId}
                onChange={(e) => setUserId(e.target.value)}
                autoFocus
              />
              <button type="submit">Start Session</button>
            </form>
          </div>
        </div>
      )}

      {!showSetup && (
        <div className="chat-container">
          <div className="chat-header">
            <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
              <Bot color="var(--accent-blue)" size={28} />
              <h1>Deva OS</h1>
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
              <span className="session-badge">{userId}</span>
              <Settings color="var(--text-secondary)" size={20} title="Settings coming soon" style={{ cursor: 'pointer' }} />
            </div>
          </div>

          <div className="messages-area">
            {messages.map((msg) => (
              <div
                key={msg.id}
                className={`message-bubble ${msg.role === 'user' ? 'message-user' : 'message-assistant'
                  }`}
              >
                {msg.role === 'assistant' ? (
                  <>
                    <ReactMarkdown remarkPlugins={[remarkGfm]}>
                      {msg.content}
                    </ReactMarkdown>
                    {msg.action && <ActionDispatcher action={msg.action} payload={msg.payload} messageId={msg.id} />}
                  </>
                ) : (
                  msg.content
                )}
              </div>
            ))}
            {isLoading && (
              <div className="message-bubble message-assistant typing-indicator">
                <div className="typing-dot"></div>
                <div className="typing-dot"></div>
                <div className="typing-dot"></div>
              </div>
            )}
            <div ref={messagesEndRef} />
          </div>

          <form className="input-area" onSubmit={handleSendMessage}>
            <input
              type="text"
              className="chat-input"
              placeholder="Ask me to draft an email, create a project, etc..."
              value={inputMessage}
              onChange={(e) => setInputMessage(e.target.value)}
              disabled={isLoading}
            />
            <button
              type="button"
              className="send-button"
              style={{ background: 'transparent', color: 'var(--text-secondary)' }}
              title="Speak"
              onClick={() => alert("Microphone functionality coming soon!")}
            >
              <Mic size={20} />
            </button>
            <button
              type="submit"
              className="send-button"
              disabled={!inputMessage.trim() || isLoading}
            >
              <Send size={20} />
            </button>
          </form>
        </div>
      )}
    </>
  );
}

export default App;
