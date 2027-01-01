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

#[cfg(test)]
mod test {
    use super::*;

    const NOW: u64 = 5_000_000;

    // The thread looks every 250 ms. `None` = Windows did not answer.
    fn look(memory: &mut Memory, from: u64, to: u64, running: Option<bool>) {
        for now in (from..=to).step_by(250) {
            memory.watched(now, running);
        }
    }

    fn watched_for_long() -> Memory {
        let mut memory = Memory::default();
        look(&mut memory, NOW - 10_000, NOW, Some(false));
        memory
    }

    // A connection that sees no screen saver itself.
    fn closed(memory: &mut Memory, now: u64) -> bool {
        memory.ask(now, Some(false)).0
    }

    #[test]
    fn remotedesk_saver_memory_control_open_while_somebody_watches() {
        let mut memory = watched_for_long();
        assert!(!closed(&mut memory, NOW));
        assert!(!closed(&mut memory, NOW + 1_900));
    }

    #[test]
    fn remotedesk_saver_memory_control_closed_for_3_seconds_after_a_saver() {
        let mut memory = watched_for_long();
        memory.watched(NOW + 250, Some(true));
        look(&mut memory, NOW + 500, NOW + 3_000, Some(false));
        assert!(closed(&mut memory, NOW + 3_249));
        assert!(!closed(&mut memory, NOW + 3_250));
    }

    #[test]
    fn remotedesk_saver_memory_control_closed_when_only_a_connection_saw_it() {
        let mut memory = watched_for_long();
        assert!(memory.ask(NOW + 100, Some(true)).0);
        look(&mut memory, NOW + 250, NOW + 3_000, Some(false));
        assert!(closed(&mut memory, NOW + 3_099));
        assert!(!closed(&mut memory, NOW + 3_100));
    }

    #[test]
    fn remotedesk_saver_memory_starts_closed() {
        let mut memory = Memory::default();
        assert!(closed(&mut memory, NOW), "before the first look");
        look(&mut memory, NOW, NOW + 3_000, Some(false));
        assert!(closed(&mut memory, NOW + 2_999));
        assert!(!closed(&mut memory, NOW + 3_000));
    }

    #[test]
    fn remotedesk_saver_memory_closed_when_nobody_watches() {
        let mut memory = watched_for_long();
        // A connection that asks again and again must not count as somebody who watches.
        for now in (NOW + 2_001..NOW + 20_000).step_by(100) {
            assert!(closed(&mut memory, now), "{} ms after the last look", now - NOW);
        }
    }

    #[test]
    fn remotedesk_saver_memory_closed_for_3_seconds_after_a_pause() {
        // The computer slept for a minute. Once a connection is the first to ask, once the thread.
        for asked_first in [true, false] {
            let mut memory = watched_for_long();
            let awake = NOW + 60_000;
            if asked_first {
                assert!(closed(&mut memory, awake));
            }
            look(&mut memory, awake, awake + 3_000, Some(false));
            assert!(closed(&mut memory, awake + 2_999), "asked first: {asked_first}");
            assert!(!closed(&mut memory, awake + 3_000), "asked first: {asked_first}");
        }
    }

    #[test]
    fn remotedesk_saver_memory_a_look_without_an_answer_is_no_look() {
        let mut memory = watched_for_long();
        look(&mut memory, NOW + 250, NOW + 2_250, None);
        assert!(closed(&mut memory, NOW + 2_250));
    }

    #[test]
    fn remotedesk_saver_memory_the_log_says_why() {
        let text = |memory: &mut Memory, now| memory.ask(now, Some(false)).1.unwrap_or("nothing");
        let mut memory = Memory::default();
        memory.watched(NOW, Some(false));
        assert!(text(&mut memory, NOW).contains("has just started"));
        assert_eq!(text(&mut memory, NOW + 100), "nothing", "once for a series of requests");
        let mut memory = watched_for_long();
        assert_eq!(text(&mut memory, NOW), "nothing");
        assert!(text(&mut memory, NOW + 9_000).contains("Nobody watched"));
        assert!(text(&mut memory, NOW + 12_000).contains("Nobody watched"));
        assert!(text(&mut Memory::default(), NOW).contains("Nobody watched"), "no look at all");
    }
}
