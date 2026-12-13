CC = qcc
CFLAGS = -Vgcc_ntox86_64 -O2 -Wall -Wextra -Werror -g
ADAPTERS ?= adapters.c
../build/dt: main.c dt.h control.c fixtures.c $(ADAPTERS) ../build/libdt.a
	mkdir -p ../build
	$(CC) $(CFLAGS) -I. main.c fixtures.c control.c $(ADAPTERS) ../build/libdt.a -lham -o $@

../build/libdt.a: dt.c dt.h
	mkdir -p ../build
	$(CC) $(CFLAGS) -c dt.c -o ../build/dt.o
	ntox86_64-ar rcs $@ ../build/dt.o
