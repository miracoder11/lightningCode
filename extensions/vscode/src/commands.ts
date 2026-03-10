/**
 * VSCode Commands
 *
 * Register and handle extension commands
 */

import * as vscode from 'vscode';
import { LightningCodeClient } from './client';
import { ChatPanel } from './chatPanel';

export function registerCommands(
    context: vscode.ExtensionContext,
    client: LightningCodeClient,
    chatPanel: ChatPanel
): void {
    // Open chat command
    context.subscriptions.push(
        vscode.commands.registerCommand('lightningCode.chat', () => {
            ChatPanel.createOrShow(context.extensionUri, client);
        })
    );

    // Explain selected code
    context.subscriptions.push(
        vscode.commands.registerCommand('lightningCode.explain', async () => {
            const editor = vscode.window.activeTextEditor;
            if (!editor) {
                vscode.window.showWarningMessage('No active editor');
                return;
            }

            const selection = editor.selection;
            if (selection.isEmpty) {
                vscode.window.showWarningMessage('Please select some code to explain');
                return;
            }

            const code = editor.document.getText(selection);
            const language = editor.document.languageId;

            try {
                await vscode.window.withProgress(
                    {
                        location: vscode.ProgressLocation.Notification,
                        title: "Lightning Code: Analyzing code...",
                        cancellable: false
                    },
                    async () => {
                        const result = await client.explain(code, language);

                        // Show result in a new document
                        const doc = await vscode.workspace.openTextDocument({
                            content: formatExplanation(result.result),
                            language: 'markdown'
                        });
                        await vscode.window.showTextDocument(doc, vscode.ViewColumn.Beside);
                    }
                );
            } catch (error) {
                vscode.window.showErrorMessage(`Error: ${error}`);
            }
        })
    );

    // Fix selected code
    context.subscriptions.push(
        vscode.commands.registerCommand('lightningCode.fix', async () => {
            const editor = vscode.window.activeTextEditor;
            if (!editor) {
                vscode.window.showWarningMessage('No active editor');
                return;
            }

            const selection = editor.selection;
            if (selection.isEmpty) {
                vscode.window.showWarningMessage('Please select some code to fix');
                return;
            }

            const code = editor.document.getText(selection);
            const language = editor.document.languageId;

            try {
                await vscode.window.withProgress(
                    {
                        location: vscode.ProgressLocation.Notification,
                        title: "Lightning Code: Fixing code...",
                        cancellable: false
                    },
                    async () => {
                        const result = await client.fix(code, language);

                        // Show diff or apply fix
                        const fixedCode = result.result?.code || result.result;
                        if (fixedCode && typeof fixedCode === 'string') {
                            editor.edit(editBuilder => {
                                editBuilder.replace(selection, fixedCode);
                            });
                            vscode.window.showInformationMessage('Code fixed!');
                        }
                    }
                );
            } catch (error) {
                vscode.window.showErrorMessage(`Error: ${error}`);
            }
        })
    );

    // Optimize selected code
    context.subscriptions.push(
        vscode.commands.registerCommand('lightningCode.optimize', async () => {
            const editor = vscode.window.activeTextEditor;
            if (!editor) {
                vscode.window.showWarningMessage('No active editor');
                return;
            }

            const selection = editor.selection;
            if (selection.isEmpty) {
                vscode.window.showWarningMessage('Please select some code to optimize');
                return;
            }

            const code = editor.document.getText(selection);
            const language = editor.document.languageId;

            try {
                await vscode.window.withProgress(
                    {
                        location: vscode.ProgressLocation.Notification,
                        title: "Lightning Code: Optimizing code...",
                        cancellable: false
                    },
                    async () => {
                        const result = await client.optimize(code, language);

                        const optimizedCode = result.result?.code || result.result;
                        if (optimizedCode && typeof optimizedCode === 'string') {
                            // Show preview
                            const doc = await vscode.workspace.openTextDocument({
                                content: optimizedCode,
                                language: language
                            });
                            await vscode.window.showTextDocument(doc, vscode.ViewColumn.Beside);
                        }
                    }
                );
            } catch (error) {
                vscode.window.showErrorMessage(`Error: ${error}`);
            }
        })
    );
}

function formatExplanation(result: any): string {
    if (typeof result === 'string') {
        return result;
    }
    if (result?.explanation) {
        return result.explanation;
    }
    return JSON.stringify(result, null, 2);
}