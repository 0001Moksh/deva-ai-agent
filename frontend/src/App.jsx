import { useState, useRef, useEffect } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { Send, Bot, User, Settings, Sparkles, CheckSquare } from 'lucide-react';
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

  const messagesEndRef = useRef(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  // Fetch available entities for dropdowns quietly when logged in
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
          content: `Hello ${userId}! I'm Deva, the Admin Chatbot. I can help you manage Students, Supervisors, Teams, and Projects. How can I assist you today?`,
          action: null
        }
      ]);
    }
  };

  const parseBotResponse = (text) => {
    let action = null;
    let cleanText = text;
    if (text.includes('[ACTION: SELECT_STUDENTS]')) {
      action = 'SELECT_STUDENTS';
      cleanText = text.replace('[ACTION: SELECT_STUDENTS]', '').trim();
    } else if (text.includes('[ACTION: SELECT_SUPERVISORS]')) {
      action = 'SELECT_SUPERVISORS';
      cleanText = text.replace('[ACTION: SELECT_SUPERVISORS]', '').trim();
    } else if (text.includes('[ACTION: CONFIRM_DELETE]')) {
      action = 'CONFIRM_DELETE';
      cleanText = text.replace('[ACTION: CONFIRM_DELETE]', '').trim();
    }
    return { cleanText, action };
  };

  const handleSendMessage = async (eOrText) => {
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
    
    // Add user message to UI
    setMessages(prev => [...prev, {
      id: Date.now(),
      role: 'user',
      content: textToSend,
      action: null
    }]);
    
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
      const { cleanText, action } = parseBotResponse(data.response);
      
      setMessages(prev => [...prev, {
        id: Date.now() + 1,
        role: 'assistant',
        content: cleanText,
        action: action
      }]);
    } catch (error) {
      console.error('Error sending message:', error);
      setMessages(prev => [...prev, {
        id: Date.now() + 1,
        role: 'assistant',
        content: `❌ Connection Error: Ensure the backend is reachable at ${API_BASE_URL}.\n\nDetail: ${error.message}`,
        action: null
      }]);
    } finally {
      setIsLoading(false);
    }
  };

  const ActionUI = ({ action, messageId }) => {
    const [selectedIds, setSelectedIds] = useState([]);
    
    
    if (!action) return null;

    if (action === 'CONFIRM_DELETE') {
      return (
        <div className="action-ui delete-confirm" style={{ borderLeftColor: '#e74c3c' }}>
          <h4 style={{ color: '#e74c3c' }}>Confirm Deletion?</h4>
          <p style={{ fontSize: '0.9rem', marginBottom: '15px' }}>Please double-check before proceeding. This action cannot be undone.</p>
          <div style={{ display: 'flex', gap: '10px' }}>
            <button 
              onClick={() => {
                handleSendMessage("Yes, confirm deletion.");
                setMessages(prev => prev.map(m => m.id === messageId ? { ...m, action: null } : m));
              }} 
              style={{ backgroundColor: '#e74c3c', color: 'white', padding: '8px 16px', borderRadius: '6px', border: 'none', cursor: 'pointer', flex: 1 }}
            >
              Yes, Delete
            </button>
            <button 
              onClick={() => {
                handleSendMessage("No, cancel deletion.");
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
           {list.length === 0 ? <p className="loading-text">Loading from database...</p> : list.map(item => (
             <div 
               key={item.id} 
               className={`select-item ${selectedIds.includes(item.id) ? 'selected' : ''}`}
               onClick={() => handleSelect(item.id)}
             >
               <input type="checkbox" checked={selectedIds.includes(item.id)} readOnly style={{cursor: 'pointer'}} />
               <span>{item.name} <small style={{opacity: 0.6, fontSize: '0.8rem'}}>({item.id})</small></span>
             </div>
           ))}
        </div>
        <button onClick={confirmSelection} disabled={selectedIds.length === 0} className="confirm-btn">
          <CheckSquare size={16} style={{marginRight: '8px'}} /> Confirm Selection
        </button>
      </div>
    );
  };

  return (
    <>
      {showSetup && (
        <div className="modal-overlay">
          <div className="modal-content">
            <Sparkles size={40} color="var(--accent-purple)" style={{ marginBottom: 15 }} />
            <h2>Welcome to Deva</h2>
            <p>Please enter a Session ID to isolate your conversation history.</p>
            <form onSubmit={handleSetupSubmit}>
              <input
                type="text"
                placeholder="e.g. admin_01, supervisor_02"
                value={userId}
                onChange={(e) => setUserId(e.target.value)}
                autoFocus
              />
              <button type="submit">Start Chat</button>
            </form>
          </div>
        </div>
      )}

      {!showSetup && (
        <div className="chat-container">
          <div className="chat-header">
            <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
              <Bot color="var(--accent-blue)" size={28} />
              <h1>Deva Admin Assistant</h1>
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
                className={`message-bubble ${
                  msg.role === 'user' ? 'message-user' : 'message-assistant'
                }`}
              >
                {msg.role === 'assistant' ? (
                  <>
                    <ReactMarkdown remarkPlugins={[remarkGfm]}>
                      {msg.content}
                    </ReactMarkdown>
                    {msg.action && <ActionUI action={msg.action} messageId={msg.id} />}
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
              placeholder="Ask me to assign a supervisor, create a team, etc..."
              value={inputMessage}
              onChange={(e) => setInputMessage(e.target.value)}
              disabled={isLoading}
            />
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
