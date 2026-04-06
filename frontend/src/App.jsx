import { useState, useRef, useEffect } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { Send, Bot, User, Settings, Sparkles, CheckSquare, AlertTriangle, Mail, Mic, CheckCircle2, Loader2, XCircle } from 'lucide-react';
import './index.css';

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000').replace(/\/$/, '');

const AgentTraceViewer = ({ steps, onComplete }) => {
  const [currentStep, setCurrentStep] = useState(0);
  const [collapsed, setCollapsed] = useState(false);

  useEffect(() => {
    if (!steps || steps.length === 0) {
      if (onComplete) onComplete();
      return;
    }
    if (currentStep < steps.length) {
      const timer = setTimeout(() => {
        setCurrentStep(prev => prev + 1);
      }, steps[currentStep].time || 800);
      return () => clearTimeout(timer);
    } else {
      setTimeout(() => setCollapsed(true), 600);
      if (onComplete) onComplete();
    }
  }, [currentStep, steps, onComplete]);

  if (!steps || steps.length === 0) return null;

  return (
    <div className="agent-trace-container" style={{ margin: '10px 0', border: '1px solid var(--glass-border)', borderRadius: '16px', padding: collapsed ? '12px 16px' : '16px', backgroundColor: 'rgba(0,0,0,0.2)', transition: 'all 0.3s' }}>
      <div onClick={() => setCollapsed(!collapsed)} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', cursor: 'pointer' }}>
        <h4 style={{ margin: '0', fontSize: '0.85rem', color: collapsed ? 'var(--success)' : 'var(--text-muted)', display: 'flex', alignItems: 'center', gap: '8px', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
          {collapsed ? <CheckCircle2 size={14} /> : <Bot size={14} />} 
          {collapsed ? 'System Processing Completed' : 'System Processing'}
        </h4>
        {currentStep >= steps.length && (
           <span style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>{collapsed ? '▼' : '▲'}</span>
        )}
      </div>
      
      {!collapsed && (
        <div style={{ marginTop: '12px' }}>
          {steps.map((step, idx) => {
            const isPast = idx < currentStep;
            const isCurrent = idx === currentStep;
            const isFuture = idx > currentStep;
            
            if (isFuture) return null;

            return (
              <div key={idx} style={{ display: 'flex', gap: '12px', alignItems: 'center', marginBottom: '10px', opacity: isPast ? 0.6 : 1, transition: 'all 0.4s' }}>
                {isPast ? <CheckCircle2 size={16} color="var(--success)" /> : null}
                {isCurrent && step.status !== 'error' ? <Loader2 size={16} color="var(--accent-purple)" className="spin-anim" /> : null}
                {step.status === 'error' ? <XCircle size={16} color="var(--danger)" /> : null}
                
                <span style={{ fontSize: '0.95rem', color: isCurrent && step.status !== 'error' ? 'var(--text-primary)' : 'var(--text-secondary)' }}>
                  {step.label}
                </span>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};

const MessageViewer = ({ msg, ActionDispatcher }) => {
  const traceAction = msg.actions?.find(a => a.action === 'AGENT_TRACE');
  const otherActions = (msg.actions?.filter(a => a.action !== 'AGENT_TRACE') || []).sort((a, b) => {
    if (a.action === 'SUGGESTIONS') return 1;
    if (b.action === 'SUGGESTIONS') return -1;
    return 0;
  });
  const [traceDone, setTraceDone] = useState(!traceAction);

  return (
    <div className="message-row" style={{ flexDirection: msg.role === 'user' ? 'row-reverse' : 'row' }}>
      <div className={`avatar-icon ${msg.role === 'user' ? 'avatar-user' : 'avatar-bot'}`}>
        {msg.role === 'user' ? <User size={18} /> : <Sparkles size={18} />}
      </div>
      <div className={`message-bubble ${msg.role === 'user' ? 'message-user' : 'message-assistant'}`}>
        {msg.role === 'assistant' ? (
          <>
            {traceAction && (!traceDone || true) && (
              <AgentTraceViewer steps={traceAction.payload?.steps} onComplete={() => setTraceDone(true)} />
            )}
            
            <div style={{ opacity: traceDone ? 1 : 0, transition: 'opacity 0.5s ease', maxHeight: traceDone ? '5000px' : '0px', overflow: 'hidden' }}>
              <ReactMarkdown remarkPlugins={[remarkGfm]}>
                {msg.content}
              </ReactMarkdown>
              {otherActions.map((act, idx) => (
                <ActionDispatcher key={idx} action={act.action} payload={act.payload} messageId={msg.id} />
              ))}
            </div>
          </>
        ) : (
          msg.content
        )}
      </div>
    </div>
  );
};

const initializeSession = () => {
  let savedId = localStorage.getItem('deva_session_id');
  if (!savedId) {
    savedId = 'user_' + Math.random().toString(36).substring(2, 10);
    localStorage.setItem('deva_session_id', savedId);
  }
  return savedId;
};

function App() {
  const [userId, setUserId] = useState(initializeSession());
  const [messages, setMessages] = useState([]);
  const [inputMessage, setInputMessage] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [showSettings, setShowSettings] = useState(false);

  const handleMicClick = () => {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognition) {
      alert("Microphone functionality is not supported in this browser.");
      return;
    }
    const recognition = new SpeechRecognition();
    recognition.lang = 'en-US';
    recognition.interimResults = false;
    
    recognition.onresult = (event) => {
      const transcript = event.results[0][0].transcript;
      setInputMessage(prev => (prev ? prev + " " + transcript : transcript));
    };
    recognition.start();
  };

  // Data for dropdowns
  const [students, setStudents] = useState([]);
  const [supervisors, setSupervisors] = useState([]);
  const [teams, setTeams] = useState([]);

  const messagesEndRef = useRef(null);
  const inputRef = useRef(null);

  useEffect(() => {
    if (!isLoading) {
      inputRef.current?.focus();
    }
  }, [isLoading]);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  useEffect(() => {
    fetch(`${API_BASE_URL}/api/students`).then(res => res.json()).then(data => setStudents(data.error ? [] : data)).catch(() => {});
    fetch(`${API_BASE_URL}/api/supervisors`).then(res => res.json()).then(data => setSupervisors(data.error ? [] : data)).catch(() => {});
    fetch(`${API_BASE_URL}/api/teams`).then(res => res.json()).then(data => setTeams(data.error ? [] : data)).catch(() => {});
  }, []);

  const parseBotResponse = (text) => {
    const actionRegex = /\[ACTION:\s*([A-Z_]+)\]/gi;
    let actions = [];
    let cleanText = text;
    let match;

    while ((match = actionRegex.exec(text)) !== null) {
      const actionName = match[1];
      const payloadStartIdx = text.indexOf('payload:', match.index);
      let payload = null;
      let jsonEndIdx = -1;

      if (payloadStartIdx !== -1 && payloadStartIdx < match.index + 200) {
        const jsonStartIdx = text.indexOf('{', payloadStartIdx);
        if (jsonStartIdx !== -1) {
          let openBrackets = 0;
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
            } catch (e) {}
          }
        }
      }

      actions.push({ action: actionName, payload });
      const blockEnd = jsonEndIdx !== -1 ? jsonEndIdx + 1 : match.index + match[0].length;
      const blockStr = text.substring(match.index, blockEnd);
      cleanText = cleanText.replace(blockStr, '');
    }

    return { cleanText: cleanText.trim(), actions };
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
        actions: []
      }]);
    }

    setIsLoading(true);

    try {
      const response = await fetch(`${API_BASE_URL}/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ user_id: userId, message: textToSend }),
      });

      const data = await response.json();
      const { cleanText, actions } = parseBotResponse(data.response);

      setMessages(prev => [...prev, {
        id: Date.now() + 1,
        role: 'assistant',
        content: cleanText,
        actions: actions
      }]);
    } catch (error) {
      setMessages(prev => [...prev, {
        id: Date.now() + 1,
        role: 'assistant',
        content: `❌ Connection Error: Ensure the backend is reachable at ${API_BASE_URL}.`,
        actions: []
      }]);
    } finally {
      setIsLoading(false);
    }
  };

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
          actions: []
        }]);
        handleSendMessage(`(System Alert: Action at ${endpoint} FAILED with error: ${result.error}.)`, true);
      } else {
        const finalMsg = result.message || successMessage || "Action completed securely.";
        setMessages(prev => [...prev, {
          id: Date.now() + 2,
          role: 'assistant',
          content: `✅ ${finalMsg}`,
          actions: []
        }]);
        handleSendMessage(`(System Alert: Action at ${endpoint} completed successfully. Do not output anything unless needed.)`, true);
      }

      setMessages(prev => prev.map(m => m.id === messageId ? { ...m, actions: [] } : m));
    } catch (err) {
      handleSendMessage(`(System Alert: Network error executing tool.)`, true);
    } finally {
      setIsLoading(false);
    }
  };

  const ActionDispatcher = ({ action, payload, messageId }) => {
    const [selectedIds, setSelectedIds] = useState([]);
    const [formData, setFormData] = useState(() => {
      const initial = {};
      if (action === 'FORM_WIZARD' && payload?.steps) {
        payload.steps.forEach(s => { if (s.default) initial[s.field] = s.default; });
      }
      return initial;
    });
    
    // Fix: Move emailData state to the top level of the component to obey Rules of Hooks
    const [emailData, setEmailData] = useState(() => {
      if (action === 'EMAIL_COMPOSER' && payload) {
        return { recipients: (payload.recipients || []).join(', '), subject: payload.subject || '', body: payload.body || '' };
      }
      return { recipients: '', subject: '', body: '' };
    });

    if (!action) return null;

    if (action === 'CONFIRM_ACTION') {
      return (
        <div className="action-ui delete-confirm">
          <h4 style={{ color: 'var(--danger)' }}>Confirm Action</h4>
          <p>{payload?.message || "Please double-check before proceeding."}</p>
          <div style={{ display: 'flex', gap: '10px' }}>
            <button onClick={() => { handleSendMessage("Yes"); setMessages(prev => prev.map(m => m.id === messageId ? { ...m, actions: [] } : m)); }} style={{ backgroundColor: 'var(--danger)', color: 'white', padding: '10px 16px', borderRadius: '12px', border: 'none', cursor: 'pointer', flex: 1 }}>Proceed</button>
            <button onClick={() => { handleSendMessage("Cancel"); setMessages(prev => prev.map(m => m.id === messageId ? { ...m, actions: [] } : m)); }} style={{ backgroundColor: '#222', color: 'white', padding: '10px 16px', borderRadius: '12px', border: 'none', cursor: 'pointer', flex: 1 }}>Cancel</button>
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
          handleSendMessage(`I filled out the form: ${JSON.stringify(formData)}`);
          setMessages(prev => prev.map(m => m.id === messageId ? { ...m, actions: [] } : m));
        }
      };

      const handleChange = (field, val) => setFormData(prev => ({ ...prev, [field]: val }));

      return (
        <div className="action-ui form-wizard">
          <h4><Sparkles size={18} /> {payload.title || "Form"}</h4>
          <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
            {payload.steps.map((step, idx) => (
              <div key={idx} style={{ display: 'flex', flexDirection: 'column' }}>
                <label style={{ fontSize: '0.85rem', fontWeight: 'bold', color: 'var(--text-secondary)' }}>{step.field.replace(/_id$/i, '').replace(/_/g, ' ').toUpperCase()}</label>
                {step.type === 'text' && <input className="chat-input" required type="text" defaultValue={step.default || ""} onChange={(e) => handleChange(step.field, e.target.value)} />}
                {step.type === 'textarea' && <textarea className="chat-input" required rows="3" defaultValue={step.default || ""} onChange={(e) => handleChange(step.field, e.target.value)} />}
                {(step.type === 'dropdown' || step.type === 'multi-select') && (
                  <select className="chat-input form-select" required multiple={step.type === 'multi-select'} defaultValue={step.default || ""} onChange={(e) => {
                    const opts = Array.from(e.target.selectedOptions, option => option.value);
                    handleChange(step.field, step.type === 'multi-select' ? opts : opts[0]);
                  }}>
                    <option value="" style={{ color: 'black' }}>Select Option...</option>
                    {(step.source === '/api/supervisors' ? supervisors : (step.source === '/api/students' ? students : (step.source === '/api/teams' ? teams : (step.options || [])))).map((opt, oIdx) => (
                      <option key={oIdx} value={opt.id || opt.value || opt} style={{ color: 'black' }}>{opt.name || opt.label || opt}</option>
                    ))}
                  </select>
                )}
              </div>
            ))}
            <button type="submit" className="form-submit-btn" style={{ marginTop: '16px' }}>Submit Data</button>
          </form>
        </div>
      );
    }

    if (action === 'EMAIL_COMPOSER' && payload) {
      return (
        <div className="action-ui email-composer">
          <h4><Mail size={16} /> Email Composer</h4>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
            <input className="chat-input" value={emailData.recipients} onChange={e => setEmailData(prev => ({ ...prev, recipients: e.target.value }))} placeholder="Recipients" />
            <input className="chat-input" value={emailData.subject} onChange={e => setEmailData(prev => ({ ...prev, subject: e.target.value }))} placeholder="Subject" />
            <textarea className="chat-input" rows="6" value={emailData.body} onChange={e => setEmailData(prev => ({ ...prev, body: e.target.value }))} placeholder="Body" />
            <div style={{ display: 'flex', gap: '10px', marginTop: '5px' }}>
              <button onClick={() => executeBackendTool('/api/tools/send_email', emailData, messageId, "Email queued.")} className="form-submit-btn" style={{ flex: 1, padding: '10px' }}>Send Email</button>
              <button onClick={() => setMessages(prev => prev.map(m => m.id === messageId ? { ...m, actions: [] } : m))} className="form-submit-btn" style={{ flex: 1, padding: '10px', background: '#333', color: 'white' }}>Discard</button>
            </div>
          </div>
        </div>
      );
    }

    if (action === 'SUGGESTIONS' && payload?.options) {
      return (
        <div className="suggestions">
          {payload.options.map((opt, idx) => (
            <button key={idx} onClick={() => handleSendMessage(opt)}>{opt}</button>
          ))}
        </div>
      );
    }

    return null;
  };

 

  const isEmpty = messages.length === 0;

  return (
    <>
      {showSettings && (
        <div className="modal-overlay">
          <div className="modal-content">
            <h2>Settings</h2>
            <p>Session: <span className="session-badge" style={{ display: 'inline-flex', marginLeft: '10px' }}>{userId}</span></p>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '15px', marginTop: '25px' }}>
              <button onClick={() => { localStorage.removeItem('deva_session_id'); window.location.reload(); }} style={{ background: 'var(--danger)', padding: '12px', border: 'none', borderRadius: '12px', color: 'white', fontWeight: 'bold', cursor: 'pointer' }}>Generate New Session ID</button>
              <button onClick={() => { setMessages([]); setShowSettings(false); }} style={{ background: '#333', padding: '12px', border: 'none', borderRadius: '12px', color: 'white', fontWeight: 'bold', cursor: 'pointer' }}>Clear Screen</button>
              <button onClick={() => setShowSettings(false)} style={{ background: 'transparent', border: '1px solid var(--glass-border)', padding: '12px', borderRadius: '12px', color: 'white', fontWeight: 'bold', cursor: 'pointer' }}>Close</button>
            </div>
          </div>
        </div>
      )}

      <div className="chat-container">
        {!isEmpty && (
          <div className="chat-header">
            <h1 style={{ fontSize: '1.4rem', fontWeight: 700, margin: 0, padding: 0 }}>Deva</h1>
            <Settings color="var(--text-secondary)" size={20} title="Settings" onClick={() => setShowSettings(true)} style={{ cursor: 'pointer' }} />
          </div>
        )}

        {isEmpty && (
          <div className="empty-state-wrapper">
            <Settings color="var(--text-muted)" size={24} title="Settings" onClick={() => setShowSettings(true)} style={{ cursor: 'pointer', position: 'absolute', top: 30, right: 30 }} />
            
            <Bot size={58} color="var(--accent-purple)" style={{ marginBottom: 15, filter: 'drop-shadow(0 0 15px rgba(168,85,247,0.4))' }} />
            <h2>Deva</h2>
            <p>AI Admin Assistant</p>
            
            <div className="input-container-centered">
              <form className="input-area" onSubmit={handleSendMessage} style={{ borderRadius: '9999px', border: '1px solid var(--glass-border)', padding: '6px' }}>
                <input
                  ref={inputRef}
                  type="text"
                  className="chat-input"
                  placeholder="Ask Deva anything..."
                  value={inputMessage}
                  onChange={(e) => setInputMessage(e.target.value)}
                  disabled={isLoading}
                  style={{ border: 'none', background: 'transparent', padding: '16px 24px', flex: 1, outline: 'none', boxShadow: 'none' }}
                  autoFocus
                />
                <button type="button" className="send-button" style={{ background: 'transparent', color: 'var(--text-secondary)', boxShadow: 'none' }} onClick={handleMicClick}>
                  <Mic size={20} />
                </button>
                <button type="submit" className="send-button" disabled={!inputMessage.trim() || isLoading} style={{ width: '48px', height: '48px', margin: '4px' }}>
                  <Send size={20} />
                </button>
              </form>
              
              {isLoading && (
                <div style={{ display: 'flex', justifyContent: 'center' }}>
                  <div className="typing-indicator" style={{ border: 'none', background: 'transparent' }}>
                    <div className="typing-dot"></div><div className="typing-dot"></div><div className="typing-dot"></div>
                  </div>
                </div>
              )}
              
              {!isLoading && (
                <div className="suggestions" style={{ justifyContent: 'center' }}>
                  <button onClick={() => handleSendMessage("Create a new project")}>Create a project</button>
                  <button onClick={() => handleSendMessage("View all teams")}>View teams</button>
                  <button onClick={() => handleSendMessage("Schedule a meeting")}>Schedule meeting</button>
                </div>
              )}
            </div>
          </div>
        )}

        {!isEmpty && (
          <>
            <div className="messages-area">
              {messages.map((msg) => (
                <MessageViewer key={msg.id} msg={msg} ActionDispatcher={ActionDispatcher} />
              ))}
              {isLoading && (
                <div className="message-row">
                  <div className="avatar-icon avatar-bot"><Sparkles size={18} /></div>
                  <div className="message-bubble message-assistant typing-indicator">
                    <div className="typing-dot"></div>
                    <div className="typing-dot"></div>
                    <div className="typing-dot"></div>
                  </div>
                </div>
              )}
              <div ref={messagesEndRef} />
            </div>
            
            <div className="input-container-bottom">
              <form className="input-area-inline" onSubmit={handleSendMessage} style={{ flex: 1, display: 'flex', gap: '12px', background: 'transparent', margin: 0, padding: 0, border: 'none' }}>
                <input
                  ref={inputRef}
                  type="text"
                  className="chat-input"
                  placeholder="Ask Deva anything..."
                  value={inputMessage}
                  onChange={(e) => setInputMessage(e.target.value)}
                  disabled={isLoading}
                  style={{ flex: 1 }}
                  autoFocus
                />
                <button type="button" className="send-button" style={{ background: 'transparent', color: 'var(--text-secondary)', boxShadow: 'none' }} onClick={handleMicClick}>
                  <Mic size={20} />
                </button>
                <button type="submit" className="send-button" disabled={!inputMessage.trim() || isLoading}>
                  <Send size={20} />
                </button>
              </form>
            </div>
          </>
        )}
      </div>
    </>
  );
}

export default App;
