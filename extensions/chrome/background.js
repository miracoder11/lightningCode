/**
 * Lightning Code Chrome Extension - Background Script
 *
 * Handles communication between content script and Lightning Code server
 */

// Server configuration
const DEFAULT_SERVER_URL = 'ws://localhost:8765';

let ws = null;
let connected = false;

// Connect to server
function connect() {
  const serverUrl = DEFAULT_SERVER_URL;

  try {
    ws = new WebSocket(serverUrl);

    ws.onopen = () => {
      connected = true;
      console.log('Lightning Code: Connected to server');
    };

    ws.onclose = () => {
      connected = false;
      console.log('Lightning Code: Disconnected from server');
      // Reconnect after 5 seconds
      setTimeout(connect, 5000);
    };

    ws.onerror = (error) => {
      console.error('Lightning Code: WebSocket error', error);
    };

    ws.onmessage = (event) => {
      try {
        const response = JSON.parse(event.data);
        // Forward response to content script
        chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
          if (tabs[0]) {
            chrome.tabs.sendMessage(tabs[0].id, {
              type: 'LIGHTNING_CODE_RESPONSE',
              data: response
            });
          }
        });
      } catch (error) {
        console.error('Lightning Code: Error parsing response', error);
      }
    };
  } catch (error) {
    console.error('Lightning Code: Connection error', error);
    setTimeout(connect, 5000);
  }
}

// Start connection
connect();

// Listen for messages from content script
chrome.runtime.onMessage.addListener((request, sender, sendResponse) => {
  if (request.type === 'LIGHTNING_CODE_REQUEST') {
    if (!connected || !ws) {
      sendResponse({ error: 'Not connected to server' });
      return true;
    }

    // Send request to server
    const message = JSON.stringify({
      jsonrpc: '2.0',
      method: request.method,
      params: request.params || {},
      id: Date.now()
    });

    ws.send(message);
    sendResponse({ success: true });
    return true;
  }

  if (request.type === 'GET_CONNECTION_STATUS') {
    sendResponse({ connected });
    return true;
  }
});

// Extension installed handler
chrome.runtime.onInstalled.addListener(() => {
  console.log('Lightning Code extension installed');
});