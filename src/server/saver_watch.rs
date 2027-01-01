//! Remembers whether a screen saver ran on this computer a moment ago, with or without a connection.
//!
//! Windows calls the computer open for a moment between the end of a screen saver and the lock.
//! Somebody who looks only in that moment cannot tell it from a computer that is in use. So one
//! thread looks all the time, and files and terminals ask what it remembers.

/// Files and terminals stay closed for so long after a screen saver was last seen.
const AFTER_A_SAVER: u64 = 3_000;

/// All times are milliseconds of one clock that goes on while the computer sleeps.
#[derive(Default)]
pub(super) struct Memory {
    seen: Option<u64>,
}

impl Memory {
    /// A look of the thread. `None` = Windows did not say whether a screen saver runs.
    pub(super) fn watched(&mut self, now: u64, running: Option<bool>) {
        if running == Some(true) {
            self.seen = Some(now);
        }
    }

    /// A connection looks once itself and then asks. Returns whether files and terminals are closed,
    /// and a line for the log.
    pub(super) fn ask(&mut self, now: u64, running: Option<bool>) -> (bool, Option<&'static str>) {
        if running == Some(true) {
            self.seen = Some(now);
        }
        let closed = self.seen.map_or(false, |t| now.saturating_sub(t) < AFTER_A_SAVER);
        (closed, None)
    }
}

#[cfg(windows)]
mod thread {
    use super::Memory;
    use crate::platform::{is_screen_saver_running, milliseconds_since_windows_started};
    use hbb_common::log;
    use std::{
        sync::{Mutex, Once},
        time::Duration,
    };

    const LOOK_EVERY: Duration = Duration::from_millis(250);

    lazy_static::lazy_static! {
        static ref MEMORY: Mutex<Memory> = Default::default();
    }

    /// Called where this program begins to take connections, whoever started it.
    pub fn start() {
        static ONCE: Once = Once::new();
        ONCE.call_once(|| {
            let thread = std::thread::Builder::new().name("saver-watch".to_owned());
            if let Err(err) = thread.spawn(watch) {
                log::error!("Nobody watches for a screen saver: {err}");
            }
        });
    }

    fn watch() {
        loop {
            let running = is_screen_saver_running();
            // The time is read after the answer and behind the lock: the computer can fall asleep at
            // any point here, and the memory must never see two times in the wrong order.
            let mut memory = MEMORY.lock().unwrap();
            memory.watched(milliseconds_since_windows_started(), running);
            drop(memory);
            std::thread::sleep(LOOK_EVERY);
        }
    }

    pub fn ask() -> (bool, Option<&'static str>) {
        let running = is_screen_saver_running();
        let mut memory = MEMORY.lock().unwrap();
        memory.ask(milliseconds_since_windows_started(), running)
    }
}

#[cfg(windows)]
pub(super) use thread::{ask, start};
