/* minitrace.c — minimal ptrace crash catcher used as ground truth
 * because gdb is not installed on this box.
 *
 * Forks the target with PTRACE_TRACEME, waits for the fatal signal,
 * then reports: signal number, fault address (siginfo si_addr),
 * RIP at the fault, and a frame-pointer backtrace (target is built
 * -O0 -fno-omit-frame-pointer, so the RBP chain is reliable).
 * Addresses are meant to be resolved with addr2line.
 */
#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <signal.h>
#include <sys/ptrace.h>
#include <sys/types.h>
#include <sys/user.h>
#include <sys/wait.h>
#include <unistd.h>
#include <errno.h>
#include <string.h>

int main(int argc, char **argv)
{
    if (argc < 2) {
        fprintf(stderr, "usage: %s <program> [args...]\n", argv[0]);
        return 2;
    }
    pid_t pid = fork();
    if (pid == 0) {
        ptrace(PTRACE_TRACEME, 0, 0, 0);
        raise(SIGSTOP);
        execvp(argv[1], &argv[1]);
        _exit(127);
    }

    int status;
    waitpid(pid, &status, 0);              /* initial SIGSTOP */
    ptrace(PTRACE_CONT, pid, 0, 0);

    for (;;) {
        if (waitpid(pid, &status, 0) < 0) {
            printf("target gone (waitpid failed)\n");
            return 0;
        }
        if (WIFEXITED(status)) {
            printf("target exited normally, code %d\n", WEXITSTATUS(status));
            return 0;
        }
        if (WIFSIGNALED(status)) {
            printf("target killed by signal %d (%s)\n",
                   WTERMSIG(status), strsignal(WTERMSIG(status)));
            return 0;
        }
        if (!WIFSTOPPED(status))
            continue;
        int sig = WSTOPSIG(status);
        if (sig == SIGTRAP) {           /* exec / ptrace event: suppress */
            ptrace(PTRACE_CONT, pid, 0, 0);
            continue;
        }
        if (sig == SIGSEGV || sig == SIGBUS || sig == SIGABRT ||
            sig == SIGILL || sig == SIGFPE) {
            siginfo_t si;
            struct user_regs_struct regs;
            ptrace(PTRACE_GETSIGINFO, pid, 0, &si);
            ptrace(PTRACE_GETREGS, pid, 0, &regs);
            printf("signal:        %d (%s)\n", sig, strsignal(sig));
            printf("fault address: %p (si_addr)\n", si.si_addr);
            printf("RIP at fault:  0x%llx\n",
                   (unsigned long long)regs.rip);
            printf("RBP chain (return addresses):\n");
            unsigned long long rbp = (unsigned long long)regs.rbp;
            for (int depth = 0; depth < 16 && rbp; depth++) {
                errno = 0;
                long ret = ptrace(PTRACE_PEEKDATA, pid,
                                  (void *)(rbp + 8), 0);
                if (errno) break;
                long next = ptrace(PTRACE_PEEKDATA, pid, (void *)rbp, 0);
                if (errno) break;
                printf("  #%d ret 0x%lx  (frame rbp 0x%llx)\n",
                       depth, ret, rbp);
                if ((unsigned long long)next <= rbp) break;
                rbp = (unsigned long long)next;
            }
            ptrace(PTRACE_KILL, pid, 0, 0);
            return 0;
        }
        /* pass the signal through */
        ptrace(PTRACE_CONT, pid, 0, (void *)(long)sig);
    }
}
