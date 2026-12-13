CC = qcc
CFLAGS = -Vgcc_ntox86_64 -O2 -Wall -Wextra -Werror -g
../build/dt: main.c dt.h dt.c fixtures.c
	mkdir -p ../build
	$(CC) $(CFLAGS) main.c fixtures.c dt.c -lham -o $@
