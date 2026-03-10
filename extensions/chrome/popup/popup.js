// Lightning Code Popup

document.addEventListener('DOMContentLoaded', () => {
  const statusDiv = document.getElementById('status');

  // Check connection status
  chrome.runtime.sendMessage({ type: 'GET_CONNECTION_STATUS' }, (response) => {
    if (response && response.connected) {
      statusDiv.textContent = '✓ Connected to server';
      statusDiv.className = 'status connected';
    } else {
      statusDiv.textContent = '✗ Not connected';
      statusDiv.className = 'status disconnected';
    }
  });

  // Open chat panel
  document.getElementById('openChat').addEventListener('click', () => {
    chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
      chrome.tabs.sendMessage(tabs[0].id, { type: 'TOGGLE_PANEL' });
      window.close();
    });
  });

  // Open settings
  document.getElementById('settings').addEventListener('click', () => {
    chrome.runtime.openOptionsPage();
    window.close();
  });
});