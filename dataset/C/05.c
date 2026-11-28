#include <stdio.h>

int main() {
    FILE *fp = fopen("data.txt", "r");
    char line[100];
    if (fp == NULL) {
        puts("cannot open file");
        return 1;
    }
    while (fgets(line, sizeof(line), fp)) {
        printf("%s", line);
    }
    fclose(fp);
    return 0;
}
