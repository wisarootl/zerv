//! Environment-sourced runtime behavior: env-var name constants and the
//! runtime config parsed from them (test backends, log forcing).

use std::env;

/// Centralized environment variable names used throughout Zerv.
/// Following uv's pattern for maintainability and documentation.
pub struct EnvVars;

impl EnvVars {
    /// Control logging verbosity (standard Rust ecosystem convention).
    ///
    /// Examples:
    /// * `RUST_LOG=zerv=debug` - Debug logs for Zerv
    /// * `RUST_LOG=trace` - Trace-level logging
    /// * `RUST_LOG=zerv::vcs=debug` - Module-specific logging
    ///
    /// See [tracing documentation](https://docs.rs/tracing-subscriber/latest/tracing_subscriber/filter/struct.EnvFilter.html)
    pub const RUST_LOG: &str = "RUST_LOG";

    /// Force logging off for CI environments (Ubuntu CI).
    ///
    /// When set to any value, all logging is disabled regardless of RUST_LOG setting.
    /// Used specifically to prevent debug log spam in Ubuntu CI.
    pub const ZERV_FORCE_RUST_LOG_OFF: &str = "ZERV_FORCE_RUST_LOG_OFF";

    /// Use native Git instead of Docker Git for tests (default: false).
    ///
    /// Set to `true` or `1` to enable native Git in test environments.
    pub const ZERV_TEST_NATIVE_GIT: &str = "ZERV_TEST_NATIVE_GIT";

    /// Enable Docker-dependent tests (default: true).
    ///
    /// Set to `false` or `0` to skip Docker tests on systems without Docker.
    pub const ZERV_TEST_DOCKER: &str = "ZERV_TEST_DOCKER";

    /// Preferred pager program for displaying manual pages.
    ///
    /// Examples:
    /// * `PAGER=less` - Use less pager
    /// * `PAGER=more` - Use more pager
    /// * `PAGER=most` - Use most pager
    ///
    /// If not set, Zerv will fall back to searching for common pagers (less, more, most).
    pub const PAGER: &str = "PAGER";

    /// Error output format on stderr.
    ///
    /// When set to `json`, a failing command writes one line
    /// `{"kind": "<ZervError variant>", "message": "<Display text>"}` instead of
    /// `error: <message>`. Any other value, or unset, keeps the plain output.
    /// The Python and JS wrappers always set it.
    pub const ZERV_ERROR_FORMAT: &str = "ZERV_ERROR_FORMAT";
}

#[derive(Debug, Clone, Default)]
pub struct ZervRuntimeConfig {
    pub test_native_git: bool,
    pub test_docker: bool,
    pub force_rust_log_off: bool,
}

impl ZervRuntimeConfig {
    pub fn load() -> Result<Self, Box<dyn std::error::Error>> {
        Ok(Self::from_lookup(|name| env::var(name).ok()))
    }

    /// Build the config from `lookup`, which returns a variable's value or `None` when unset.
    fn from_lookup(lookup: impl Fn(&str) -> Option<String>) -> Self {
        let parse = |name: &str, default: bool| match lookup(name) {
            Some(val) => val == "true" || val == "1",
            None => default,
        };
        ZervRuntimeConfig {
            test_native_git: parse(EnvVars::ZERV_TEST_NATIVE_GIT, false),
            test_docker: parse(EnvVars::ZERV_TEST_DOCKER, true),
            force_rust_log_off: parse(EnvVars::ZERV_FORCE_RUST_LOG_OFF, false),
        }
    }

    pub fn should_use_native_git(&self) -> bool {
        self.test_native_git
    }

    pub fn should_run_docker_tests(&self) -> bool {
        self.test_docker
    }

    pub fn should_force_rust_log_off(&self) -> bool {
        self.force_rust_log_off
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn config_from(vars: &[(&str, &str)]) -> ZervRuntimeConfig {
        ZervRuntimeConfig::from_lookup(|name| {
            vars.iter()
                .find(|(key, _)| *key == name)
                .map(|(_, val)| val.to_string())
        })
    }

    #[test]
    fn test_default_config() {
        let config = config_from(&[]);
        assert!(!config.should_use_native_git());
        assert!(config.should_run_docker_tests());
        assert!(!config.should_force_rust_log_off());
    }

    #[test]
    fn test_native_git_env_var() {
        let config = config_from(&[(EnvVars::ZERV_TEST_NATIVE_GIT, "true")]);
        assert!(config.should_use_native_git());
        assert!(config.should_run_docker_tests());
        assert!(!config.should_force_rust_log_off());
    }

    #[test]
    fn test_docker_tests_env_var() {
        let config = config_from(&[(EnvVars::ZERV_TEST_DOCKER, "true")]);
        assert!(!config.should_use_native_git());
        assert!(config.should_run_docker_tests());
        assert!(!config.should_force_rust_log_off());
    }

    #[test]
    fn test_both_env_vars() {
        let config = config_from(&[
            (EnvVars::ZERV_TEST_NATIVE_GIT, "true"),
            (EnvVars::ZERV_TEST_DOCKER, "true"),
        ]);
        assert!(config.should_use_native_git());
        assert!(config.should_run_docker_tests());
        assert!(!config.should_force_rust_log_off());
    }

    #[test]
    fn test_false_values() {
        let config = config_from(&[
            (EnvVars::ZERV_TEST_NATIVE_GIT, "false"),
            (EnvVars::ZERV_TEST_DOCKER, "false"),
            (EnvVars::ZERV_FORCE_RUST_LOG_OFF, "false"),
        ]);
        assert!(!config.should_use_native_git());
        assert!(!config.should_run_docker_tests());
        assert!(!config.should_force_rust_log_off());
    }

    #[test]
    fn test_force_rust_log_off_env_var() {
        let config = config_from(&[(EnvVars::ZERV_FORCE_RUST_LOG_OFF, "true")]);
        assert!(!config.should_use_native_git());
        assert!(config.should_run_docker_tests());
        assert!(config.should_force_rust_log_off());
    }
}
