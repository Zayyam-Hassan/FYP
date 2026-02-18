/**
 * Doctors API service
 */
import { apiClient } from './api';

export interface Doctor {
  id: string;
  doctor_id: string;
  name: string;
  specialization: string;
  email?: string;
  phone?: string;
  neo4j_doctor_uri?: string;
  created_at: string;
  updated_at: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  limit: number;
  pages: number;
}

class DoctorsService {
  async getDoctors(params?: {
    search?: string;
    page?: number;
    limit?: number;
  }): Promise<PaginatedResponse<Doctor>> {
    const queryParams = new URLSearchParams();
    if (params?.search) queryParams.append('search', params.search);
    if (params?.page) queryParams.append('page', params.page.toString());
    if (params?.limit) queryParams.append('limit', params.limit.toString());

    const query = queryParams.toString();
    return await apiClient.get<PaginatedResponse<Doctor>>(
      `/doctors${query ? `?${query}` : ''}`
    );
  }

  async getDoctor(doctorId: string): Promise<Doctor> {
    return await apiClient.get<Doctor>(`/doctors/${doctorId}`);
  }
}

export const doctorsService = new DoctorsService();


