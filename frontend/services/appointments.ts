/**
 * Appointments API service
 */
import { apiClient } from './api';

export interface Appointment {
  id: string;
  patient_id: string;
  doctor_id: string;
  scheduled_at: string;
  status: 'scheduled' | 'completed' | 'cancelled' | 'no_show';
  reason: string;
  notes?: string;
  created_at: string;
  updated_at: string;
}

export interface AppointmentCreate {
  patient_id: string;
  doctor_id: string;
  scheduled_at: string; // ISO datetime string
  status?: 'scheduled' | 'completed' | 'cancelled' | 'no_show';
  reason: string;
  notes?: string;
}

export interface AppointmentUpdate {
  scheduled_at?: string;
  status?: 'scheduled' | 'completed' | 'cancelled' | 'no_show';
  reason?: string;
  notes?: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  limit: number;
  pages: number;
}

class AppointmentsService {
  async createAppointment(data: AppointmentCreate): Promise<Appointment> {
    return await apiClient.post<Appointment>('/appointments', {
      ...data,
      status: data.status || 'scheduled',
    });
  }

  async getAppointments(params?: {
    patient_id?: string;
    doctor_id?: string;
    status?: string;
    start_date?: string;
    end_date?: string;
    page?: number;
    limit?: number;
  }): Promise<PaginatedResponse<Appointment>> {
    const queryParams = new URLSearchParams();
    if (params?.patient_id) queryParams.append('patient_id', params.patient_id);
    if (params?.doctor_id) queryParams.append('doctor_id', params.doctor_id);
    if (params?.status) queryParams.append('status', params.status);
    if (params?.start_date) queryParams.append('start_date', params.start_date);
    if (params?.end_date) queryParams.append('end_date', params.end_date);
    if (params?.page) queryParams.append('page', params.page.toString());
    if (params?.limit) queryParams.append('limit', params.limit.toString());

    const query = queryParams.toString();
    return await apiClient.get<PaginatedResponse<Appointment>>(
      `/appointments${query ? `?${query}` : ''}`
    );
  }

  async getAppointment(appointmentId: string): Promise<Appointment> {
    return await apiClient.get<Appointment>(`/appointments/${appointmentId}`);
  }

  async updateAppointment(
    appointmentId: string,
    data: AppointmentUpdate
  ): Promise<Appointment> {
    return await apiClient.put<Appointment>(`/appointments/${appointmentId}`, data);
  }

  async deleteAppointment(appointmentId: string): Promise<void> {
    await apiClient.delete(`/appointments/${appointmentId}`);
  }
}

export const appointmentsService = new AppointmentsService();


