CC ?= cc
CPPFLAGS ?= -Isrc
CFLAGS ?= -std=c11 -O2 -g -Wall -Wextra -Wpedantic
LDLIBS ?= -pthread
.PHONY: all clean test
all: bin/collector bin/loggen
bin:
	mkdir -p $@
bin/collector: src/main.c src/student.c src/provided.c src/lab.h | bin
	$(CC) $(CPPFLAGS) $(CFLAGS) $(LDFLAGS) -o $@ src/main.c src/student.c src/provided.c $(LDLIBS)
bin/loggen: src/generator.c | bin
	$(CC) $(CPPFLAGS) $(CFLAGS) $(LDFLAGS) -o $@ $< $(LDLIBS)
bin/unit: tests/unit.c src/student.c src/provided.c src/lab.h | bin
	$(CC) $(CPPFLAGS) $(CFLAGS) $(LDFLAGS) -o $@ tests/unit.c src/student.c src/provided.c $(LDLIBS)
test: all bin/unit
	./bin/unit
clean:
	rm -rf bin

# ---- added by the team: extra tests, integration tests, sanitizer builds ----
.PHONY: check integration tsan asan
bin/extra: tests/extra.c src/student.c src/provided.c src/lab.h | bin
	$(CC) $(CPPFLAGS) $(CFLAGS) $(LDFLAGS) -o $@ tests/extra.c src/student.c src/provided.c $(LDLIBS)
check: test bin/extra
	./bin/extra
	python3 tests/integration.py
integration: all
	python3 tests/integration.py
tsan: | bin
	$(CC) $(CPPFLAGS) -std=c11 -O1 -g -fsanitize=thread -o bin/extra-tsan tests/extra.c src/student.c src/provided.c $(LDLIBS)
	$(CC) $(CPPFLAGS) -std=c11 -O1 -g -fsanitize=thread -o bin/collector-tsan src/main.c src/student.c src/provided.c $(LDLIBS)
asan: | bin
	$(CC) $(CPPFLAGS) -std=c11 -O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer -o bin/extra-asan tests/extra.c src/student.c src/provided.c $(LDLIBS)
	$(CC) $(CPPFLAGS) -std=c11 -O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer -o bin/collector-asan src/main.c src/student.c src/provided.c $(LDLIBS)
