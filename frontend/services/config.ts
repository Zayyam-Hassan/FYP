/**
 * API Configuration
 */

// For development, use your local machine's IP address if testing on physical device
// For emulator/simulator, localhost works
// Example: 'http://192.168.1.100:8000/api/v1' for physical device
export const API_BASE_URL = __DEV__
  ? 'http://localhost:8000/api/v1'
  : 'https://your-production-api.com/api/v1';

// Alternative: Use environment variable
// export const API_BASE_URL = process.env.EXPO_PUBLIC_API_URL || 'http://localhost:8000/api/v1';


