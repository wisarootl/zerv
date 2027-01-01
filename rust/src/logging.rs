use tracing_subscriber::fmt::MakeWriter;
use tracing_subscriber::{
    EnvFilter,
    fmt,
};

use crate::cli::style::has_colour;
use crate::config::EnvVars;

/// Initialize logging based on --verbose flag and RUST_LOG environment variable
///
/// Verbosity levels (simple and practical):
/// - false (default): error only
/// - true (-v / --verbose): debug (sufficient for all debugging)
///
/// Priority order:
/// 1. RUST_LOG environment variable (if set) - full control
/// 2. --verbose flag - enables debug level
/// 3. Default - error level only (Rust standard)
pub fn init_logging(verbose: bool) {
    let _result = subscriber_builder(verbose, std::io::stderr).try_init();
}

/// Run `f` with zerv's stderr logging active for this thread only, as the
/// library's `verbose` option. Unlike [`init_logging`], it leaves the global
/// subscriber alone, so it never clashes with the caller's own `tracing` setup.
pub fn with_scoped_logging<T>(verbose: bool, f: impl FnOnce() -> T) -> T {
    with_scoped_logging_to(verbose, std::io::stderr, f)
}

fn with_scoped_logging_to<T, W>(verbose: bool, writer: W, f: impl FnOnce() -> T) -> T
where
    W: for<'w> MakeWriter<'w> + Send + Sync + 'static,
{
    if !verbose {
        return f();
    }
    tracing::subscriber::with_default(subscriber_builder(verbose, writer).finish(), f)
}

fn subscriber_builder<W>(
    verbose: bool,
    writer: W,
) -> fmt::SubscriberBuilder<
    fmt::format::DefaultFields,
    fmt::format::Format<fmt::format::Compact>,
    EnvFilter,
    W,
>
where
    W: for<'w> MakeWriter<'w> + Send + Sync + 'static,
{
    fmt()
        .with_writer(writer)
        .with_ansi(has_colour(&std::io::stderr()))
        .with_env_filter(log_filter(verbose))
        .with_target(false)
        .compact()
}

fn log_filter(verbose: bool) -> EnvFilter {
    let config = crate::config::ZervRuntimeConfig::load().unwrap_or_default();
    EnvFilter::new(filter_directive(
        verbose,
        config.should_force_rust_log_off(),
        std::env::var(EnvVars::RUST_LOG).ok(),
    ))
}

fn filter_directive(verbose: bool, force_off: bool, rust_log: Option<String>) -> String {
    if force_off {
        // ZERV_FORCE_RUST_LOG_OFF is set to true/1 - force logging off for CI
        "off".to_string()
    } else if let Some(rust_log) = rust_log {
        rust_log
    } else if verbose {
        "zerv=debug".to_string()
    } else {
        "error".to_string()
    }
}

#[cfg(test)]
mod tests {
    use std::sync::Arc;
    use std::sync::atomic::{
        AtomicUsize,
        Ordering,
    };

    use rstest::rstest;
    use serial_test::serial;
    use tracing::{
        Event,
        Subscriber,
    };
    use tracing_subscriber::Layer;
    use tracing_subscriber::layer::{
        Context,
        SubscriberExt,
    };

    use super::*;

    struct EventCounter(Arc<AtomicUsize>);

    impl<S: Subscriber> Layer<S> for EventCounter {
        fn on_event(&self, _event: &Event<'_>, _ctx: Context<'_, S>) {
            self.0.fetch_add(1, Ordering::SeqCst);
        }
    }

    #[rstest]
    #[case::verbose_takes_over(true, 1)]
    #[case::quiet_leaves_caller_subscriber(false, 2)]
    fn test_with_scoped_logging_restores_caller_subscriber(
        #[case] verbose: bool,
        #[case] caller_events: usize,
    ) {
        let count = Arc::new(AtomicUsize::new(0));
        let caller = tracing_subscriber::registry().with(EventCounter(count.clone()));

        let returned = tracing::subscriber::with_default(caller, || {
            let returned = with_scoped_logging_to(verbose, std::io::sink, || {
                tracing::error!("inside scoped call");
                7
            });
            tracing::error!("after scoped call");
            returned
        });

        assert_eq!(returned, 7);
        assert_eq!(
            count.load(Ordering::SeqCst),
            caller_events,
            "a verbose call keeps its events from the caller, which gets them again afterwards"
        );
    }

    #[test]
    #[serial]
    fn test_init_logging_does_not_panic() {
        let result = std::panic::catch_unwind(|| {
            init_logging(false);
        });
        assert!(
            result.is_ok(),
            "init_logging should not panic with verbose=false"
        );
        assert_eq!(filter_directive(false, false, None), "error");
    }

    #[test]
    #[serial]
    fn test_init_logging_with_verbose_flag() {
        let result = std::panic::catch_unwind(|| {
            init_logging(true);
        });
        assert!(
            result.is_ok(),
            "init_logging should not panic with verbose=true"
        );
        assert_eq!(filter_directive(true, false, None), "zerv=debug");
    }

    #[test]
    #[serial]
    fn test_init_logging_with_rust_log_env() {
        unsafe {
            std::env::set_var(EnvVars::RUST_LOG, "debug");
        }
        let result = std::panic::catch_unwind(|| {
            init_logging(false);
        });
        unsafe {
            std::env::remove_var(EnvVars::RUST_LOG);
        }
        assert!(
            result.is_ok(),
            "init_logging should not panic with RUST_LOG set"
        );
    }

    #[test]
    #[serial]
    fn test_init_logging_with_force_rust_log_off() {
        unsafe {
            std::env::set_var(EnvVars::ZERV_FORCE_RUST_LOG_OFF, "true");
        }
        let result = std::panic::catch_unwind(|| {
            init_logging(false);
        });
        unsafe {
            std::env::remove_var(EnvVars::ZERV_FORCE_RUST_LOG_OFF);
        }
        assert!(
            result.is_ok(),
            "init_logging should not panic with ZERV_FORCE_RUST_LOG_OFF set"
        );
    }
}
