import { useState, useEffect, useRef } from 'react';
import axios from 'axios';

const styles = {
  container: {
    display: 'flex',
    flexDirection: 'column',
    height: '100%',
    fontFamily: 'sans-serif',
    border: '1px solid #ddd',
    borderRadius: '8px',
    overflow: 'hidden',
    backgroundColor: '#fff',
  },
  header: {
    padding: '12px 16px',
    borderBottom: '1px solid #ddd',
    fontWeight: 'bold',
    fontSize: '16px',
    backgroundColor: '#f8f9fa',
  },
  history: {
    flex: 1,
    overflowY: 'auto',
    padding: '16px',
    display: 'flex',
    flexDirection: 'column',
    gap: '12px',
  },
  messageBubble: (role) => ({
    maxWidth: '75%',
    padding: '10px 14px',
    borderRadius: '12px',
    lineHeight: '1.5',
    wordBreak: 'break-word',
    alignSelf: role === 'user' ? 'flex-end' : 'flex-start',
    backgroundColor: role === 'user' ? '#0d6efd' : '#f0f0f0',
    color: role === 'user' ? '#fff' : '#212529',
  }),
  roleLabel: (role) => ({
    fontSize: '11px',
    marginBottom: '4px',
    color: role === 'user' ? '#6c757d' : '#6c757d',
    textAlign: role === 'user' ? 'right' : 'left',
  }),
  messageWrapper: (role) => ({
    display: 'flex',
    flexDirection: 'column',
    alignItems: role === 'user' ? 'flex-end' : 'flex-start',
  }),
  spinner: {
    display: 'flex',
    alignItems: 'center',
    gap: '8px',
    color: '#6c757d',
    fontSize: '14px',
    padding: '4px 0',
  },
  spinnerDot: {
    width: '8px',
    height: '8px',
    borderRadius: '50%',
    backgroundColor: '#6c757d',
    animation: 'pulse 1s infinite',
  },
  errorBanner: {
    margin: '8px 16px',
    padding: '10px 14px',
    backgroundColor: '#f8d7da',
    color: '#842029',
    borderRadius: '6px',
    fontSize: '14px',
    display: 'flex',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  dismissBtn: {
    background: 'none',
    border: 'none',
    cursor: 'pointer',
    color: '#842029',
    fontWeight: 'bold',
    fontSize: '16px',
    lineHeight: 1,
    padding: '0 4px',
  },
  inputArea: {
    borderTop: '1px solid #ddd',
    padding: '12px',
    display: 'flex',
    gap: '8px',
    backgroundColor: '#f8f9fa',
  },
  textarea: {
    flex: 1,
    resize: 'none',
    padding: '8px 12px',
    borderRadius: '6px',
    border: '1px solid #ced4da',
    fontSize: '14px',
    lineHeight: '1.5',
    outline: 'none',
    fontFamily: 'inherit',
  },
  sendBtn: (disabled) => ({
    padding: '8px 18px',
    borderRadius: '6px',
    border: 'none',
    backgroundColor: disabled ? '#adb5bd' : '#0d6efd',
    color: '#fff',
    cursor: disabled ? 'not-allowed' : 'pointer',
    fontWeight: 'bold',
    fontSize: '14px',
    alignSelf: 'flex-end',
    transition: 'background-color 0.2s',
  }),
};

export default function ChatPanel() {
  const [sessionId] = useState(() => crypto.randomUUID());
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState(null);
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isLoading]);

  const sendMessage = async () => {
    const text = input.trim();
    if (!text || isLoading) return;

    setInput('');
    setError(null);
    setMessages((prev) => [...prev, { role: 'user', content: text }]);
    setIsLoading(true);

    try {
      const { data } = await axios.post('/chat/message', {
        session_id: sessionId,
        message: text,
      });
      setMessages((prev) => [...prev, { role: 'assistant', content: data.response }]);
    } catch (err) {
      const detail = err.response?.data?.detail || err.message || 'Something went wrong.';
      setError(detail);
    } finally {
      setIsLoading(false);
    }
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && e.ctrlKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  const isDisabled = isLoading;

  return (
    <div style={styles.container}>
      <div style={styles.header}>Chat</div>

      <div style={styles.history}>
        {messages.map((msg, i) => (
          <div key={i} style={styles.messageWrapper(msg.role)}>
            <div style={styles.roleLabel(msg.role)}>
              {msg.role === 'user' ? 'You' : 'Assistant'}
            </div>
            <div style={styles.messageBubble(msg.role)}>{msg.content}</div>
          </div>
        ))}

        {isLoading && (
          <div style={styles.spinner}>
            <div style={styles.spinnerDot} />
            <span>Thinking…</span>
          </div>
        )}

        <div ref={bottomRef} />
      </div>

      {error && (
        <div style={styles.errorBanner}>
          <span>{error}</span>
          <button style={styles.dismissBtn} onClick={() => setError(null)} aria-label="Dismiss error">
            ×
          </button>
        </div>
      )}

      <div style={styles.inputArea}>
        <textarea
          rows={3}
          style={styles.textarea}
          placeholder="Type a message… (Ctrl+Enter to send)"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
          disabled={isDisabled}
        />
        <button
          style={styles.sendBtn(isDisabled || !input.trim())}
          onClick={sendMessage}
          disabled={isDisabled || !input.trim()}
        >
          Send
        </button>
      </div>
    </div>
  );
}
