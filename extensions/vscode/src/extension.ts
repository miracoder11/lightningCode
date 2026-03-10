/**
 * Lightning Code VSCode Extension
 *
 * Main extension entry point
 */

import * as vscode from 'vscode';
import { LightningCodeClient } from './client';
import { ChatPanel } from './chatPanel';
import { registerCommands } from './commands';

let client: LightningCodeClient | null = null;
let chatPanel: ChatPanel | null = null;

export function activate(context: vscode.ExtensionContext) {
    console.log('Lightning Code extension is activating...');

    // Get configuration
    const config = vscode.workspace.getConfiguration('lightningCode');
    const serverUrl = config.get<string>('serverUrl', 'ws://localhost:8765');
    const autoConnect = config.get<boolean>('autoConnect', true);

    // Create client
    client = new LightningCodeClient(serverUrl);

    // Create chat panel
    chatPanel = new ChatPanel(context.extensionUri, client);

    // Register commands
    registerCommands(context, client, chatPanel);

    // Auto connect if configured
    if (autoConnect) {
        client.connect().catch(err => {
            vscode.window.showWarningMessage(
                `Lightning Code: Could not connect to server at ${serverUrl}. ` +
                'Make sure the Lightning Code server is running.'
            );
        });
    }

    // Status bar item
    const statusBarItem = vscode.window.createStatusBarItem(
        vscode.StatusBarAlignment.Right,
        100
    );
    statusBarItem.text = "$(hubot) Lightning Code";
    statusBarItem.command = 'lightningCode.chat';
    statusBarItem.tooltip = 'Open Lightning Code Chat';
    statusBarItem.show();
    context.subscriptions.push(statusBarItem);

    console.log('Lightning Code extension activated!');
}

export function deactivate() {
    if (client) {
        client.disconnect();
    }
    if (chatPanel) {
        chatPanel.dispose();
    }
}