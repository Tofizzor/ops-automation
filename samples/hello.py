import sys

name = sys.argv[1] if len(sys.argv) > 1 else "world"
tone = "friendly"

for i, arg in enumerate(sys.argv[2:], start=2):
    if arg == "--tone" and i + 1 < len(sys.argv):
        tone = sys.argv[i + 1]
        break
    if arg.startswith("--tone="):
        tone = arg.split("=", 1)[1]
        break

greetings = {
    "friendly": f"Hello, {name}!",
    "formal": f"Good day, {name}.",
    "casual": f"Hey {name}!",
}
print(greetings.get(tone, f"Hello, {name}!"))
