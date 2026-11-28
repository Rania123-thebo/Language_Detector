#include <stdio.h>
#include <stdlib.h>

struct node {
    int value;
    struct node *next;
};

int main(void) {
    struct node *head = malloc(sizeof(struct node));
    if (head == NULL) {
        fprintf(stderr, "out of memory\n");
        return 1;
    }
    head->value = 42;
    head->next = NULL;
    printf("value = %d\n", head->value);
    free(head);
    return 0;
}
