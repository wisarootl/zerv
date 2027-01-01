import assert from "node:assert/strict"
import { execFileSync, spawnSync } from "node:child_process"
import { copyFileSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, writeFileSync } from "node:fs"
import { tmpdir } from "node:os"
import { join } from "node:path"
import { before, describe, test } from "node:test"
import { fileURLToPath } from "node:url"

const PACKAGE_DIR = fileURLToPath(new URL("..", import.meta.url))
const SCRIPT = join(PACKAGE_DIR, "scripts", "platform-packages.ts")
const VERSION = "1.2.3"

const ASSETS = [
    "zerv-x86_64-unknown-linux-gnu",
    "zerv-aarch64-unknown-linux-gnu",
    "zerv-x86_64-unknown-linux-musl",
    "zerv-aarch64-unknown-linux-musl",
    "zerv-x86_64-apple-darwin",
    "zerv-aarch64-apple-darwin",
    "zerv-x86_64-pc-windows-msvc.exe",
    "zerv-aarch64-pc-windows-msvc.exe",
]

const EXPECTED = {
    "@wisl/zerv-linux-x64": { os: ["linux"], cpu: ["x64"], libc: ["glibc"], binary: "zerv" },
    "@wisl/zerv-linux-arm64": { os: ["linux"], cpu: ["arm64"], libc: ["glibc"], binary: "zerv" },
    "@wisl/zerv-linux-x64-musl": { os: ["linux"], cpu: ["x64"], libc: ["musl"], binary: "zerv" },
    "@wisl/zerv-linux-arm64-musl": { os: ["linux"], cpu: ["arm64"], libc: ["musl"], binary: "zerv" },
    "@wisl/zerv-darwin-x64": { os: ["darwin"], cpu: ["x64"], binary: "zerv" },
    "@wisl/zerv-darwin-arm64": { os: ["darwin"], cpu: ["arm64"], binary: "zerv" },
    "@wisl/zerv-win32-x64": { os: ["win32"], cpu: ["x64"], binary: "zerv.exe" },
    "@wisl/zerv-win32-arm64": { os: ["win32"], cpu: ["arm64"], binary: "zerv.exe" },
} as const

interface Manifest {
    name: string
    version: string
    os?: string[]
    cpu?: string[]
    libc?: string[]
    files?: string[]
    scripts?: Record<string, string>
    optionalDependencies?: Record<string, string>
}

function tmpDir(): string {
    return mkdtempSync(join(tmpdir(), "zerv-js-platform-packages-"))
}

function readManifest(dir: string): Manifest {
    return JSON.parse(readFileSync(join(dir, "package.json"), "utf8")) as Manifest
}

function binariesDir(assets: string[]): string {
    const dir = tmpDir()
    for (const asset of assets) {
        writeFileSync(join(dir, asset), `binary ${asset}`)
    }
    return dir
}

function mainPackageCopy(): string {
    const dir = tmpDir()
    copyFileSync(join(PACKAGE_DIR, "package.json"), join(dir, "package.json"))
    return dir
}

function runScript(binaries: string, out: string, main: string, ...extra: string[]) {
    const args = ["--binaries", binaries, "--out", out, "--version", VERSION]
    return spawnSync(process.execPath, [SCRIPT, ...args, "--main-package", main, ...extra], {
        encoding: "utf8",
    })
}

describe("platform-packages script", () => {
    const out = join(tmpDir(), "packages")
    const main = mainPackageCopy()
    const packageDirs = new Map<string, string>()

    before(() => {
        const result = runScript(binariesDir(ASSETS), out, main)
        assert.equal(result.status, 0, result.stderr)
        for (const entry of readdirSync(out)) {
            packageDirs.set(readManifest(join(out, entry)).name, join(out, entry))
        }
    })

    test("writes one package per build target", () => {
        assert.deepEqual([...packageDirs.keys()].sort(), Object.keys(EXPECTED).sort())
    })

    for (const [name, expected] of Object.entries(EXPECTED)) {
        test(`${name} has os, cpu, libc, version and only the binary`, () => {
            const dir = packageDirs.get(name)
            assert.ok(dir, `${name} not generated`)
            const manifest = readManifest(dir)
            assert.equal(manifest.version, VERSION)
            assert.deepEqual(manifest.os, expected.os)
            assert.deepEqual(manifest.cpu, expected.cpu)
            assert.deepEqual(manifest.libc, "libc" in expected ? expected.libc : undefined)
            assert.deepEqual(manifest.files, [expected.binary])
            assert.equal(manifest.scripts, undefined)

            const [packed] = JSON.parse(
                execFileSync("npm", ["pack", "--dry-run", "--json", "--ignore-scripts"], {
                    cwd: dir,
                    encoding: "utf8",
                    shell: process.platform === "win32",
                })
            ) as [{ name: string; version: string; files: { path: string; mode: number }[] }]
            assert.equal(packed.name, name)
            assert.equal(packed.version, VERSION)
            assert.deepEqual(
                packed.files.map((file) => file.path).sort(),
                ["package.json", expected.binary].sort()
            )
            if (process.platform !== "win32") {
                const binary = packed.files.find((file) => file.path === expected.binary)
                assert.equal((binary?.mode ?? 0) & 0o111, 0o111, `${expected.binary} not executable`)
            }
        })
    }

    test("writes the main package's optionalDependencies and version", () => {
        const manifest = readManifest(main)
        assert.equal(manifest.version, VERSION)
        assert.deepEqual(
            manifest.optionalDependencies,
            Object.fromEntries(Object.keys(EXPECTED).map((name) => [name, VERSION]))
        )
    })

    test("fails naming a missing binary", () => {
        const result = runScript(binariesDir(ASSETS.slice(1)), join(tmpDir(), "out"), mainPackageCopy())
        assert.notEqual(result.status, 0)
        assert.match(result.stderr, /zerv-x86_64-unknown-linux-gnu/)
    })
})

describe("platform-packages script with --target", () => {
    const MUSL = "x86_64-unknown-linux-musl"

    test("writes only the named packages, and pins every package in the main one", () => {
        const out = join(tmpDir(), "packages")
        const main = mainPackageCopy()

        const result = runScript(binariesDir([`zerv-${MUSL}`]), out, main, "--target", MUSL)

        assert.equal(result.status, 0, result.stderr)
        assert.deepEqual(readdirSync(out), ["zerv-linux-x64-musl"])
        assert.deepEqual(
            readManifest(main).optionalDependencies,
            Object.fromEntries(Object.keys(EXPECTED).map((name) => [name, VERSION]))
        )
    })

    test("fails naming the missing binary of a named target", () => {
        const args = [join(tmpDir(), "out"), mainPackageCopy(), "--target", MUSL] as const
        const result = runScript(binariesDir(ASSETS.slice(0, 1)), ...args)
        assert.notEqual(result.status, 0)
        assert.match(result.stderr, /missing binary .*zerv-x86_64-unknown-linux-musl/)
    })

    test("fails naming an unknown target", () => {
        const args = [join(tmpDir(), "out"), mainPackageCopy(), "--target", "riscv"] as const
        const result = runScript(binariesDir(ASSETS), ...args)
        assert.notEqual(result.status, 0)
        assert.match(result.stderr, /unknown target: riscv/)
    })
})

test("binaries directory may hold other files", () => {
    const binaries = binariesDir([...ASSETS, "zerv-unrelated.txt"])
    mkdirSync(join(binaries, "nested"))
    const result = runScript(binaries, join(tmpDir(), "out"), mainPackageCopy())
    assert.equal(result.status, 0, result.stderr)
})
