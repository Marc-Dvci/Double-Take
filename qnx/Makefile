CC = qcc
CFLAGS = -Vgcc_ntox86_64 -O2 -Wall -Wextra -Werror -g
ADAPTERS ?= adapters.c
SERVICE ?= ../examples/label_queue.c
../build/dt: main.c dt.h queue.h control.c fixtures.c $(ADAPTERS) $(SERVICE) ../build/libdt.a
	mkdir -p ../build
	$(CC) $(CFLAGS) -I. main.c fixtures.c control.c $(ADAPTERS) $(SERVICE) ../build/libdt.a -lham -o $@

../build/libdt.a: dt.c dt.h
	mkdir -p ../build
	$(CC) $(CFLAGS) -c dt.c -o ../build/dt.o
	ntox86_64-ar rcs $@ ../build/dt.o

../build/dt-threaded: main.c dt.h queue.h control.c fixtures.c $(ADAPTERS) $(SERVICE) ../build/libdt.a
	$(CC) $(CFLAGS) -DDT_THREADED -I. main.c fixtures.c control.c $(ADAPTERS) $(SERVICE) ../build/libdt.a -lham -o $@
