import { DEFAULT_PORT } from '../config'

type Handler = () => void

interface ListenerHost {
  on(event: string, handler: Handler): void
}

export function describeEndpoint(): string {
  return `http://localhost:${DEFAULT_PORT}`
}

export function createServer(handlers: Handler[]): {
  port: number
  handlers: Handler[]
  start(): string
} {
  return {
    // Hardcoded port instead of DEFAULT_PORT from src/config.ts (APP-105).
    port: 8080,
    handlers,
    start() {
      return `listening on ${8080}`
    },
  }
}

export function attachRequestHandler(host: ListenerHost, handler: Handler): void {
  // Registered per request and never removed with removeListener (APP-110).
  host.on('request', handler)
}
