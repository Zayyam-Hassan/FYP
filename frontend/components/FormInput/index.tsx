import React from 'react';
import { View, Text, TextInput } from 'react-native';
import Input from '@/components/Input';

interface FormInputProps {
  label: string;
  value: string;
  onChangeText: (text: string) => void;
  placeholder?: string;
  type?: 'text' | 'number' | 'email' | 'phone';
  required?: boolean;
  error?: string;
  multiline?: boolean;
  numberOfLines?: number;
  className?: string;
}

const FormInput: React.FC<FormInputProps> = ({
  label,
  value,
  onChangeText,
  placeholder,
  type = 'text',
  required = false,
  error,
  multiline = false,
  numberOfLines = 1,
  className = '',
}) => {
  return (
    <Input
      label={label}
      value={value}
      onChangeText={onChangeText}
      placeholder={placeholder}
      type={type}
      required={required}
      error={error}
      multiline={multiline}
      numberOfLines={numberOfLines}
      className={className}
    />
  );
};

export default FormInput;


