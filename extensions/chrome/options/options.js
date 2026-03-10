// Lightning Code Options Page

document.addEventListener('DOMContentLoaded', () => {
  // Load saved settings
  chrome.storage.sync.get(['serverUrl'], (result) => {
    if (result.serverUrl) {
      document.getElementById('serverUrl').value = result.serverUrl;
    }
  });

  // Save settings
  document.getElementById('save').addEventListener('click', () => {
    const serverUrl = document.getElementById('serverUrl').value;
    chrome.storage.sync.set({ serverUrl }, () => {
      alert('Settings saved!');
    });
  });
});