/**
 * Lightning Code Client
 *
 * WebSocket client for communicating with the Lightning Code server
 */

import * as vscode from 'vscode';
import WebSocket from 'ws';

export interface RequestResult {
    success: boolean;
    result?: any;
    error?: string;
}

export class LightningCodeClient {
    private ws: WebSocket | null = null;
    private requestId = 0;
    private pendingRequests: Map<number, {
        resolve: (value: any) => void,
        reject: (error: any) => void
    }> = new Map();
    private connected = false;

    constructor(private serverUrl: string) {}

    async connect(): Promise<void> {
        return new Promise((resolve, reject) => {
            try {
                this.ws = new WebSocket(this.serverUrl);

                this.ws.on('open', () => {
                    this.connected = true;
                    vscode.window.showInformationMessage('Lightning Code: Connected to server');
                    resolve();
                });

                this.ws.on('message', (data: string) => {
                    this.handleMessage(data);
                });

                this.ws.on('close', () => {
                    this.connected = false;
                    vscode.window.showWarningMessage('Lightning Code: Disconnected from server');
                });

                this.ws.on('error', (error) => {
                    this.connected = false;
                    reject(error);
                });
            } catch (error) {
                reject(error);
            }
        });
    }

    disconnect(): void {
        if (this.ws) {
            this.ws.close();
            this.ws = null;
            this.connected = false;
        }
    }

    isConnected(): boolean {
        return this.connected;
    }

    async request(method: string, params: any = {}): Promise<RequestResult> {
        if (!this.connected || !this.ws) {
            throw new Error('Not connected to server');
        }

        const id = ++this.requestId;
        const request = {
            jsonrpc: '2.0',
            method,
            params,
            id
        };

        return new Promise((resolve, reject) => {
            this.pendingRequests.set(id, { resolve, reject });
            this.ws!.send(JSON.stringify(request));

            // Timeout after 60 seconds
            setTimeout(() => {
                if (this.pendingRequests.has(id)) {
                    this.pendingRequests.delete(id);
                    reject(new Error('Request timeout'));
                }
            }, 60000);
        });
    }

    /**
     * Run a coding task
     */
    async run(prompt: string): Promise<RequestResult> {
        return this.request('run', { prompt });
    }

    /**
     * Explain code
     */
    async explain(code: string, language: string): Promise<RequestResult> {
        return this.request('explain', { code, language });
    }

    /**
     * Fix code
     */
    async fix(code: string, language: string): Promise<RequestResult> {
        return this.request('fix', { code, language });
    }

    /**
     * Optimize code
     */
    async optimize(code: string, language: string): Promise<RequestResult> {
        return this.request('optimize', { code, language });
    }

    private handleMessage(data: string): void {
        try {
            const response = JSON.parse(data.toString());

            if (response.id !== undefined) {
                const pending = this.pendingRequests.get(response.id);
                if (pending) {
                    this.pendingRequests.delete(response.id);

                    if (response.error) {
                        pending.reject(new Error(response.error.message || 'Unknown error'));
                    } else {
                        pending.resolve({
                            success: true,
                            result: response.result
                        });
                    }
                }
            }
        } catch (error) {
            console.error('Error handling message:', error);
        }
    }
}