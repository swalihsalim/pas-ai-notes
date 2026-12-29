"""Step 1 check: make one real note. Run: python -m scripts.try_ai"""
import sys

import ai

TEXT = """A stack is a linear data structure that follows Last In, First Out (LIFO).
push(x) adds x to the top. pop() removes and returns the top item. peek() returns the
top item without removing it. In an array-based stack all three take O(1) time.
Popping an empty stack is called underflow. Pushing to a full fixed-size stack is
called overflow. Stacks are used for function calls, undo, and matching brackets.
Example in Python: stack = []; stack.append(5); stack.pop()"""

sys.stdout.reconfigure(encoding="utf-8")
try:
    note, usage = ai.generate_note([TEXT], "Stacks", "Data Structures",
                                   "Exam focused", "Beginner")
except ai.AIError as error:
    sys.exit(f"Failed ({error.kind}): {error}")

print(note.model_dump_json(indent=2))
print(usage)
