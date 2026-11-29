"""Interactive local command-line interface."""

from __future__ import annotations

from .core import ShamlanCore


def main() -> None:
    core = ShamlanCore()
    print("SHAMLAN AI 0.1.0 — النواة الأولية")
    print("الأوامر: help | note نص | pending | memory كلمة | exit")
    while True:
        try:
            line = input("shamlan> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nإلى اللقاء.")
            break
        if not line:
            continue
        if line in {"exit", "quit"}:
            break
        if line == "help":
            print("note نص: حفظ توجيهك محليًا")
            print("pending: عرض المعرفة التي تنتظر المراجعة")
            print("memory كلمة: البحث في المعرفة المعتمدة")
        elif line.startswith("note "):
            print(core.owner_instruction(line[5:]))
        elif line == "pending":
            for item in core.memory.pending():
                print(f"#{item['id']} [{item['confidence']:.2f}] {item['title']}: {item['content']}")
        elif line.startswith("memory"):
            query = line[6:].strip()
            results = core.memory.search(query)
            if not results:
                print("لا توجد معرفة معتمدة مطابقة.")
            for item in results:
                print(f"#{item['id']} {item['title']}: {item['content']}")
        else:
            print("أمر غير معروف. اكتب help.")
