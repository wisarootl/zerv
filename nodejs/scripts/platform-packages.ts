/**
 * Generate the npm platform packages from a directory of GitHub release binaries
 * (named `zerv-<rust target>[.exe]`), and pin them in the main package's
 * `optionalDependencies` at the same version.
 *
 * Usage: node scripts/platform-packages.ts --binaries <dir> --out <dir> --version <version>
 *        [--main-package <dir>] [--target <rust target>]...
 * Without --target it writes the package of every target.
 */
import { chmodSync, copyFileSync, mkdirSync, readFileSync, statSync, writeFileSync } from "node:fs"
import { join } from "node:path"
import { parseArgs } from "node:util"

import { PLATFORM_TARGETS, type PlatformTarget } from "../src/platforms.ts"

const REPOSITORY = {
    type: "git",
    url: "git+https://github.com/wislertt/zerv.git",
}

function assetName(target: PlatformTarget): string {
    return `zerv-${target.rustTarget}${target.os === "win32" ? ".exe" : ""}`
}

function packageDirName(target: PlatformTarget): string {
    return target.packageName.replace(/^@[^/]+\//, "")
}

function writeJson(path: string, value: unknown): void {
    writeFileSync(path, `${JSON.stringify(value, null, 4)}\n`)
}

function writePlatformPackage(target: PlatformTarget, binaries: string, out: string, version: string) {
    const source = join(binaries, assetName(target))
    if (!statSync(source, { throwIfNoEntry: false })?.isFile()) {
        throw new Error(`missing binary for ${target.packageName}: ${source}`)
    }
    const dir = join(out, packageDirName(target))
    mkdirSync(dir, { recursive: true })
    const binary = join(dir, target.binary)
    copyFileSync(source, binary)
    chmodSync(binary, 0o755)
    writeJson(join(dir, "package.json"), {
        name: target.packageName,
        version,
        description: `The zerv binary for ${target.rustTarget}, used by the zerv-version package`,
        license: "Apache-2.0",
        repository: REPOSITORY,
        os: [target.os],
        cpu: [target.cpu],
        ...(target.libc === undefined ? {} : { libc: [target.libc] }),
        files: [target.binary],
        preferUnplugged: true,
    })
}

function pinOptionalDependencies(mainPackage: string, version: string): void {
    const path = join(mainPackage, "package.json")
    const manifest = JSON.parse(readFileSync(path, "utf8")) as Record<string, unknown>
    manifest.version = version
    manifest.optionalDependencies = Object.fromEntries(
        PLATFORM_TARGETS.map((target) => [target.packageName, version])
    )
    writeJson(path, manifest)
}

function selectTargets(names: string[] | undefined): readonly PlatformTarget[] {
    const unknown = names?.filter(
        (name) => !PLATFORM_TARGETS.some((target) => target.rustTarget === name)
    )
    if (unknown?.length) {
        throw new Error(`unknown target: ${unknown.join(", ")}`)
    }
    return PLATFORM_TARGETS.filter((target) => names?.includes(target.rustTarget) ?? true)
}

function main(): void {
    const { values } = parseArgs({
        options: {
            binaries: { type: "string" },
            out: { type: "string" },
            version: { type: "string" },
            "main-package": { type: "string" },
            target: { type: "string", multiple: true },
        },
        strict: true,
    })
    const { binaries, out, version } = values
    if (!binaries || !out || !version) {
        throw new Error("--binaries, --out and --version are required")
    }
    for (const target of selectTargets(values.target)) {
        writePlatformPackage(target, binaries, out, version)
    }
    if (values["main-package"]) {
        pinOptionalDependencies(values["main-package"], version)
    }
}

try {
    main()
} catch (error) {
    process.stderr.write(
        `platform-packages: ${error instanceof Error ? error.message : String(error)}\n`
    )
    process.exitCode = 1
}
