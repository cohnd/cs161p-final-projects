import sys, time
print("start")
with open("Data\Info.TXT") as f:
    print("file says:", f.read().strip())
name = input("name? ")
print("hello", name)
print("cols", __import__("shutil").get_terminal_size().columns > 20)
try:
    while True:
        time.sleep(0.05)
except KeyboardInterrupt:
    print("caught ctrl-c")
    sys.exit(3)
