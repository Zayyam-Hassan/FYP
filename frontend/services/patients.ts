/**
 * Patients API service
 */
import { apiClient } from './api';
import { PatientFormValues } from '@/interfaces/patient';

export interface Patient {
  id: string;
  patient_id: string;
  demographics: {
    age: number;
    gender: 'Male' | 'Female' | 'Other';
  };
  lab_tests?: {
    hba1c?: number;
    glucose?: number;
    cholesterol?: number;
    hdl?: number;
    ldl?: number;
    triglycerides?: number;
    urea?: number;
    creatinine?: number;
  };
  vital_signs?: {
    bmi?: number;
    systolic_bp?: number;
    diastolic_bp?: number;
  };
  lifestyle?: {
    smoking?: string;
    drinking?: string;
    exercise?: string;
  };
  conditions: string[];
  created_at: string;
  updated_at: string;
}

export interface PatientListItem {
  id: string;
  patient_id: string;
  demographics: {
    age: number;
    gender: 'Male' | 'Female' | 'Other';
  };
  conditions: string[];
  created_at: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  limit: number;
  pages: number;
}

class PatientsService {
  async createPatient(data: PatientFormValues): Promise<Patient> {
    const payload = {
      patient_id: data.patient_id,
      demographics: {
        age: typeof data.age === 'string' ? parseInt(data.age, 10) : data.age,
        gender: data.gender,
      },
      lab_tests: data.lab_tests ? Object.fromEntries(
        Object.entries(data.lab_tests).map(([key, value]) => [
          key,
          typeof value === 'string' && value !== '' ? parseFloat(value) : value,
        ]).filter(([_, value]) => value !== '' && value !== null && value !== undefined)
      ) : undefined,
      vital_signs: data.vital_signs ? Object.fromEntries(
        Object.entries(data.vital_signs).map(([key, value]) => [
          key,
          typeof value === 'string' && value !== '' ? parseFloat(value) : value,
        ]).filter(([_, value]) => value !== '' && value !== null && value !== undefined)
      ) : undefined,
      lifestyle: data.lifestyle ? Object.fromEntries(
        Object.entries(data.lifestyle).filter(([_, value]) => value !== '' && value !== null && value !== undefined)
      ) : undefined,
      conditions: data.conditions,
    };

    return await apiClient.post<Patient>('/patients', payload);
  }

  async getPatients(params?: {
    search?: string;
    page?: number;
    limit?: number;
  }): Promise<PaginatedResponse<PatientListItem>> {
    const queryParams = new URLSearchParams();
    if (params?.search) queryParams.append('search', params.search);
    if (params?.page) queryParams.append('page', params.page.toString());
    if (params?.limit) queryParams.append('limit', params.limit.toString());

    const query = queryParams.toString();
    return await apiClient.get<PaginatedResponse<PatientListItem>>(
      `/patients${query ? `?${query}` : ''}`
    );
  }

  async getPatient(patientId: string): Promise<Patient> {
    return await apiClient.get<Patient>(`/patients/${patientId}`);
  }

  async updatePatient(patientId: string, data: PatientFormValues): Promise<Patient> {
    const payload: any = {};
    
    if (data.age !== undefined || data.gender !== undefined) {
      payload.demographics = {
        age: typeof data.age === 'string' ? parseInt(data.age, 10) : data.age,
        gender: data.gender,
      };
    }
    
    if (data.lab_tests) {
      const labTests = Object.fromEntries(
        Object.entries(data.lab_tests).map(([key, value]) => [
          key,
          typeof value === 'string' && value !== '' ? parseFloat(value) : value,
        ]).filter(([_, value]) => value !== '' && value !== null && value !== undefined)
      );
      if (Object.keys(labTests).length > 0) {
        payload.lab_tests = labTests;
      }
    }
    
    if (data.vital_signs) {
      const vitalSigns = Object.fromEntries(
        Object.entries(data.vital_signs).map(([key, value]) => [
          key,
          typeof value === 'string' && value !== '' ? parseFloat(value) : value,
        ]).filter(([_, value]) => value !== '' && value !== null && value !== undefined)
      );
      if (Object.keys(vitalSigns).length > 0) {
        payload.vital_signs = vitalSigns;
      }
    }
    
    if (data.lifestyle) {
      const lifestyle = Object.fromEntries(
        Object.entries(data.lifestyle).filter(([_, value]) => value !== '' && value !== null && value !== undefined)
      );
      if (Object.keys(lifestyle).length > 0) {
        payload.lifestyle = lifestyle;
      }
    }
    
    if (data.conditions !== undefined) {
      payload.conditions = data.conditions;
    }

    return await apiClient.put<Patient>(`/patients/${patientId}`, payload);
  }

  async deletePatient(patientId: string): Promise<void> {
    await apiClient.delete(`/patients/${patientId}`);
  }
}

export const patientsService = new PatientsService();

