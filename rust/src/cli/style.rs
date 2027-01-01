use anstream::stream::RawStream;
use anstream::{
    AutoStream,
    ColorChoice,
};
use clap::builder::styling::{
    AnsiColor,
    Effects,
    Styles,
};

const HEADING: clap::builder::styling::Style = AnsiColor::Green.on_default().effects(Effects::BOLD);

pub const STYLES: Styles = Styles::styled()
    .header(HEADING)
    .usage(HEADING)
    .literal(AnsiColor::Cyan.on_default().effects(Effects::BOLD))
    .placeholder(AnsiColor::Cyan.on_default());

// A heading inside a help text, as `STYLES` draws its own; clap strips it where there is no colour
macro_rules! heading {
    ($title:literal) => {
        concat!("\x1b[1m\x1b[32m", $title, "\x1b[0m")
    };
}
pub(crate) use heading;

// The rule clap applies to its help and errors, so ours agree with it
pub fn has_colour(stream: &impl RawStream) -> bool {
    AutoStream::choice(stream) != ColorChoice::Never
}

/// Colour the `✓` that opens a line of `zerv check`'s report.
pub fn green_ticks(report: &str) -> String {
    let green = AnsiColor::Green.on_default();
    report.replace("\n✓", &format!("\n{green}✓{green:#}"))
}
