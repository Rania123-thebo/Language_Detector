import { Injectable } from '@angular/core';

enum Role { Admin, User }

@Injectable()
export class AuthService {
  constructor(private readonly http: HttpClient) {}

  async login(name: string, password: string): Promise<boolean> {
    const res = await this.http.post<boolean>('/login', { name, password });
    return res;
  }
}
