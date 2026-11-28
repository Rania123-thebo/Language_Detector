#include <stdio.h>
#include <string.h>

typedef struct {
    char name[32];
    int age;
} Person;

void show(Person *p) {
    printf("%s is %d\n", p->name, p->age);
}

int main(int argc, char *argv[]) {
    Person p;
    strcpy(p.name, "Ali");
    p.age = 20;
    show(&p);
    return 0;
}
