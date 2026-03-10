# Lightning Code VSCode Extension

A VSCode extension for Lightning Code - AI-powered coding assistant.

## Features

- **Chat Interface**: Interactive chat panel for coding assistance
- **Explain Code**: Select code and get detailed explanations
- **Fix Code**: Automatically fix issues in selected code
- **Optimize Code**: Get optimization suggestions for selected code

## Installation

1. Build the extension:
   ```bash
   cd extensions/vscode
   npm install
   npm run compile
   ```

2. Install in VSCode:
   - Open VSCode
   - Go to Extensions view (Cmd+Shift+X)
   - Click "..." menu → "Install from VSIX"
   - Select the built extension

## Configuration

Add these settings in VSCode settings.json:

```json
{
  "lightningCode.serverUrl": "ws://localhost:8765",
  "lightningCode.autoConnect": true
}
```

## Usage

1. Start the Lightning Code server
2. Open VSCode
3. Use commands:
   - `Cmd+Shift+P` → "Lightning Code: Open Chat"
   - Select code → Right-click → "Lightning Code: Explain"

## Development

```bash
# Watch for changes
npm run watch

# Run tests
npm test
```