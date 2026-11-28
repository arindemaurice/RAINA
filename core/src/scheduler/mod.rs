//! Task Priority Queue & Background Scheduler (`core/scheduler`).
//! Author: Arinde Maurice

use std::collections::VecDeque;

#[derive(Debug, Default)]
pub struct TaskScheduler {
    queue: VecDeque<(u8, String)>,
}

impl TaskScheduler {
    pub fn new() -> Self {
        Self {
            queue: VecDeque::new(),
        }
    }

    pub fn enqueue(&mut self, task_id: impl Into<String>, priority: u8) {
        let id = task_id.into();
        self.queue.retain(|(_, existing)| existing != &id);
        self.queue.push_back((priority, id));
        let mut vec: Vec<(u8, String)> = self.queue.drain(..).collect();
        // Higher numeric priority executes first
        vec.sort_by(|a, b| b.0.cmp(&a.0));
        self.queue.extend(vec);
    }

    pub fn pop_next(&mut self) -> Option<String> {
        self.queue.pop_front().map(|(_, id)| id)
    }

    pub fn remove(&mut self, task_id: &str) {
        self.queue.retain(|(_, id)| id != task_id);
    }

    pub fn len(&self) -> usize {
        self.queue.len()
    }

    pub fn is_empty(&self) -> bool {
        self.queue.is_empty()
    }
}
