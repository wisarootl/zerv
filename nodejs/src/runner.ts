import { spawn, spawnSync } from "node:child_process"

import { ERROR_FORMAT_ENV, ERROR_FORMAT_JSON, parseError, stripErrorLine } from "./errors.js"
import { findZervBin } from "./find-zerv-bin.js"

export type FlagKind = "switch" | "value" | "optional_value" | "repeated"

export interface Flag {
    readonly flag: string
    readonly kind: FlagKind
}

export type FlagTable = Readonly<Record<string, Flag>>

export function buildArgs(
    command: string,
    flags: FlagTable,
    positionals: readonly string[],
    options: object
): string[] {
    const args = [command]
    for (const [name, value] of Object.entries(options)) {
        if (!Object.hasOwn(flags, name)) {
            throw new TypeError(`zerv ${command}: unknown option ${JSON.stringify(name)}`)
        }
        if (value === undefined || value === null || value === false) {
            continue
        }

        const { flag, kind } = flags[name] as Flag
        if (kind === "switch" || (kind === "optional_value" && value === true)) {
            args.push(flag)
        } else if (kind === "repeated") {
            const items: unknown[] = Array.isArray(value) ? value : [value]
            for (const item of items) {
                args.push(`${flag}=${String(item)}`)
            }
        } else {
            args.push(`${flag}=${String(value)}`)
        }
    }
    if (positionals.length > 0) {
        // `--` keeps a version like "-1.2.3" from being read as a flag
        args.push("--", ...positionals)
    }
    return args
}

function withStdinSource(options: object, stdin: string | null | undefined): object {
    const { source } = options as { source?: unknown }
    if (stdin === undefined || stdin === null || (source !== undefined && source !== null)) {
        return options
    }
    return { ...options, source: "stdin" }
}

function forwardLogs(options: object, stderr: string): void {
    if ((options as { verbose?: unknown }).verbose) {
        process.stderr.write(stripErrorLine(stderr))
    }
}

function env(): NodeJS.ProcessEnv {
    // NO_COLOR beats an inherited CLICOLOR_FORCE: callers get text without escape codes
    return { ...process.env, [ERROR_FORMAT_ENV]: ERROR_FORMAT_JSON, NO_COLOR: "1" }
}

// zerv can exit before the input is written; Windows reports that as EOF or EPIPE
function isUnreadStdin(error: NodeJS.ErrnoException): boolean {
    return error.code === "EPIPE" || error.code === "EOF"
}

export function run(
    command: string,
    flags: FlagTable,
    positionals: readonly string[],
    options: object,
    stdin?: string
): Promise<string> {
    return new Promise((resolve, reject) => {
        const args = buildArgs(command, flags, positionals, withStdinSource(options, stdin))
        const child = spawn(findZervBin(), args, { env: env(), stdio: "pipe" })
        let stdout = ""
        let stderr = ""
        child.stdout.setEncoding("utf8").on("data", (chunk: string) => (stdout += chunk))
        child.stderr.setEncoding("utf8").on("data", (chunk: string) => (stderr += chunk))
        child.on("error", reject)
        child.on("close", (code) => {
            forwardLogs(options, stderr)
            if (code === 0) {
                resolve(stdout.trim())
            } else {
                reject(parseError(stderr))
            }
        })
        child.stdin.on("error", (error) => {
            if (!isUnreadStdin(error)) {
                reject(error)
            }
        })
        child.stdin.end(stdin ?? "")
    })
}

export function runSync(
    command: string,
    flags: FlagTable,
    positionals: readonly string[],
    options: object,
    stdin?: string
): string {
    const args = buildArgs(command, flags, positionals, withStdinSource(options, stdin))
    const result = spawnSync(findZervBin(), args, {
        env: env(),
        input: stdin ?? "",
        encoding: "utf8",
    })
    if (result.error && !isUnreadStdin(result.error)) {
        throw result.error
    }
    forwardLogs(options, result.stderr)
    if (result.status !== 0) {
        throw parseError(result.stderr)
    }
    return result.stdout.trim()
}
