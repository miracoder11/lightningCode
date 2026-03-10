/**
 * Lightning Code Chrome Extension - Content Script
 *
 * Injected into web pages to provide Lightning Code functionality
 */

// Create floating button
function createFloatingButton() {
  // Check if already exists
  if (document.getElementById('lightning-code-btn')) {
    return;
  }

  const button = document.createElement('button');
  button.id = 'lightning-code-btn';
  button.innerHTML = '⚡';
  button.title = 'Lightning Code';

  Object.assign(button.style, {
    position: 'fixed',
    bottom: '20px',
    right: '20px',
    width: '50px',
    height: '50px',
    borderRadius: '50%',
    border: 'none',
    backgroundColor: '#4a90d9',
    color: 'white',
    fontSize: '24px',
    cursor: 'pointer',
    zIndex: '999999',
    boxShadow: '0 2px 10px rgba(0, 0, 0, 0.2)',
    transition: 'transform 0.2s'
  });

  button.addEventListener('mouseenter', () => {
    button.style.transform = 'scale(1.1)';
  });

  button.addEventListener('mouseleave', () => {
    button.style.transform = 'scale(1)';
  });

  button.addEventListener('click', () => {
    togglePanel();
  });

  document.body.appendChild(button);
}

// Chat panel
let panelVisible = false;

function togglePanel() {
  if (panelVisible) {
    hidePanel();
  } else {
    showPanel();
  }
}

function showPanel() {
  if (document.getElementById('lightning-code-panel')) {
    return;
  }

  const panel = document.createElement('div');
  panel.id = 'lightning-code-panel';

  panel.innerHTML = `
    <div class="lc-header">
      <span class="lc-title">⚡ Lightning Code</span>
      <button class="lc-close">×</button>
    </div>
    <div class="lc-messages" id="lc-messages"></div>
    <div class="lc-input-area">
      <input type="text" id="lc-input" placeholder="Ask anything..." />
      <button id="lc-send">Send</button>
    </div>
  `;

  Object.assign(panel.style, {
    position: 'fixed',
    bottom: '80px',
    right: '20px',
    width: '400px',
    height: '500px',
    backgroundColor: 'white',
    borderRadius: '10px',
    boxShadow: '0 4px 20px rgba(0, 0, 0, 0.3)',
    zIndex: '999998',
    display: 'flex',
    flexDirection: 'column',
    fontFamily: '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
  });

  document.body.appendChild(panel);

  // Add styles
  const style = document.createElement('style');
  style.textContent = `
    .lc-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding: 12px 16px;
      background: #4a90d9;
      color: white;
      border-radius: 10px 10px 0 0;
    }
    .lc-title {
      font-weight: bold;
      font-size: 14px;
    }
    .lc-close {
      background: none;
      border: none;
      color: white;
      font-size: 20px;
      cursor: pointer;
      padding: 0;
      line-height: 1;
    }
    .lc-messages {
      flex: 1;
      overflow-y: auto;
      padding: 16px;
      background: #f5f5f5;
    }
    .lc-message {
      margin-bottom: 12px;
      padding: 10px;
      border-radius: 8px;
      max-width: 85%;
    }
    .lc-message.user {
      background: #4a90d9;
      color: white;
      margin-left: auto;
    }
    .lc-message.assistant {
      background: white;
      border: 1px solid #ddd;
    }
    .lc-input-area {
      display: flex;
      padding: 12px;
      border-top: 1px solid #ddd;
      gap: 8px;
    }
    #lc-input {
      flex: 1;
      padding: 8px 12px;
      border: 1px solid #ddd;
      border-radius: 4px;
      font-size: 14px;
    }
    #lc-send {
      padding: 8px 16px;
      background: #4a90d9;
      color: white;
      border: none;
      border-radius: 4px;
      cursor: pointer;
    }
  `;
  document.head.appendChild(style);

  // Setup event listeners
  const closeBtn = panel.querySelector('.lc-close');
  const input = panel.querySelector('#lc-input');
  const sendBtn = panel.querySelector('#lc-send');

  closeBtn.addEventListener('click', hidePanel);
  sendBtn.addEventListener('click', sendMessage);
  input.addEventListener('keypress', (e) => {
    if (e.key === 'Enter') sendMessage();
  });

  panelVisible = true;
}

function hidePanel() {
  const panel = document.getElementById('lightning-code-panel');
  if (panel) {
    panel.remove();
  }
  panelVisible = false;
}

function addMessage(type, content) {
  const messagesDiv = document.getElementById('lc-messages');
  if (!messagesDiv) return;

  const messageDiv = document.createElement('div');
  messageDiv.className = `lc-message ${type}`;
  messageDiv.textContent = content;
  messagesDiv.appendChild(messageDiv);
  messagesDiv.scrollTop = messagesDiv.scrollHeight;
}

async function sendMessage() {
  const input = document.getElementById('lc-input');
  if (!input) return;

  const text = input.value.trim();
  if (!text) return;

  addMessage('user', text);
  input.value = '';

  try {
    // Send to background script
    const response = await chrome.runtime.sendMessage({
      type: 'LIGHTNING_CODE_REQUEST',
      method: 'run',
      params: { prompt: text }
    });

    if (response.error) {
      addMessage('assistant', `Error: ${response.error}`);
    }
    // Response will come via background -> content message
  } catch (error) {
    addMessage('assistant', `Error: ${error.message}`);
  }
}

// Listen for responses from background
chrome.runtime.onMessage.addListener((request, sender, sendResponse) => {
  if (request.type === 'LIGHTNING_CODE_RESPONSE') {
    const data = request.data;
    if (data.result) {
      addMessage('assistant', typeof data.result === 'string' ? data.result : JSON.stringify(data.result));
    }
  }
});

// Initialize
createFloatingButton();