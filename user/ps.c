// ps -- list the processes, using the getprocs() system call.
#include "kernel/types.h"
#include "user/user.h"
#include "user/pslib.h"

int
main(int argc, char *argv[])
{
  if (ps_print() < 0) {
    fprintf(2, "ps: getprocs failed\n");
    exit(1);
  }
  exit(0);
}
