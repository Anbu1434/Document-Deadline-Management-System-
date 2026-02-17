import React, { useState, useCallback, useMemo } from 'react';
import axios from 'axios';
import {
    Container, Typography, Box, Button, Paper,
    Table, TableBody, TableCell, TableContainer, TableRow,
    Alert, Chip, CircularProgress,
} from '@mui/material';
import CloudUploadIcon from '@mui/icons-material/CloudUpload';
import CheckCircleOutlineIcon from '@mui/icons-material/CheckCircleOutline';

// =============================================================================
// CONFIGURATION
// =============================================================================

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

const ACCEPTED_FILE_TYPES = '.pdf,.docx,.txt,.png,.jpg,.jpeg,.tiff,.bmp';
const MAX_FILE_SIZE_MB = 10;
const MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024;

// =============================================================================
// HELPERS
// =============================================================================

/**
 * Map document status to MUI Chip color.
 */
const getStatusColor = (status) => {
    if (!status) return 'default';
    if (status.includes('Active')) return 'success';
    if (status.includes('Expiring')) return 'warning';
    if (status.includes('Expired')) return 'error';
    if (status.includes('Not Started')) return 'info';
    return 'default';
};

/**
 * Format file size for display.
 */
const formatFileSize = (bytes) => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
};



const RESULT_FIELDS = [
    { label: 'Document Name', key: 'document_name' },
    { label: 'Start Date', key: 'start_date' },
    { label: 'End Date', key: 'end_date' },
    { label: 'Days Remaining', key: 'days_remaining_formatted' },
    { label: 'Parties Involved', key: 'counterparty_name' },
    { label: 'Jurisdiction', key: 'jurisdiction' },
    { label: 'Notice Period', key: 'notice_period' },
];

const ResultTable = React.memo(({ data }) => (
    <TableContainer>
        <Table size="small">
            <TableBody>
                {RESULT_FIELDS.map(({ label, key }) => (
                    <TableRow key={key}>
                        <TableCell
                            variant="head"
                            sx={{ fontWeight: 600, width: '40%' }}
                        >
                            {label}
                        </TableCell>
                        <TableCell>{data[key] || '—'}</TableCell>
                    </TableRow>
                ))}
            </TableBody>
        </Table>
    </TableContainer>
));

ResultTable.displayName = 'ResultTable';

// =============================================================================
// RESULT DISPLAY COMPONENT
// =============================================================================

const ResultDisplay = React.memo(({ result }) => {
    const { extracted_data } = result;

    return (
        <Box>
            {extracted_data.warning && (
                <Alert severity="warning" sx={{ mb: 3 }}>
                    {extracted_data.warning}
                </Alert>
            )}

            <Alert
                severity="success"
                icon={<CheckCircleOutlineIcon />}
                sx={{ mb: 2 }}
            >
                {result.message}
            </Alert>

            <Paper elevation={3} sx={{ p: 3 }}>
                <Typography variant="h5" gutterBottom>
                    Extraction Results
                </Typography>

                <Box sx={{ mb: 2, display: 'flex', gap: 1, flexWrap: 'wrap' }}>
                    <Chip
                        label={extracted_data.status || 'Unknown'}
                        color={getStatusColor(extracted_data.status)}
                        sx={{ fontSize: '0.9rem', px: 1 }}
                    />
                    <Chip
                        label={extracted_data.document_type || 'Unknown Type'}
                        variant="outlined"
                        sx={{ fontSize: '0.9rem', px: 1 }}
                    />
                </Box>

                <ResultTable data={extracted_data} />

                <Box
                    sx={{
                        mt: 2,
                        fontSize: '0.8rem',
                        color: 'text.secondary',
                        display: 'flex',
                        gap: 2,
                        flexWrap: 'wrap',
                    }}
                >
                    <span>Method: {extracted_data.extraction_method}</span>
                    <span>Format: {extracted_data.file_format}</span>
                </Box>
            </Paper>
        </Box>
    );
});

ResultDisplay.displayName = 'ResultDisplay';

// =============================================================================
// MAIN APP COMPONENT
// =============================================================================

function App() {
    const [file, setFile] = useState(null);
    const [loading, setLoading] = useState(false);
    const [result, setResult] = useState(null);
    const [error, setError] = useState(null);

    const handleFileChange = useCallback((e) => {
        const selectedFile = e.target.files[0];
        if (!selectedFile) return;

        // Client-side file size validation
        if (selectedFile.size > MAX_FILE_SIZE_BYTES) {
            setError(`File too large (${formatFileSize(selectedFile.size)}). Maximum: ${MAX_FILE_SIZE_MB} MB.`);
            setFile(null);
            return;
        }

        setFile(selectedFile);
        setError(null);
        setResult(null);
    }, []);

    const handleUpload = useCallback(async () => {
        if (!file) {
            setError('Please select a file first.');
            return;
        }

        setLoading(true);
        setError(null);
        setResult(null);

        const formData = new FormData();
        formData.append('file', file);

        try {
            const response = await axios.post(
                `${API_BASE_URL}/api/contracts/upload/`,
                formData,
                {
                    headers: { 'Content-Type': 'multipart/form-data' },
                    timeout: 60000, // 60s timeout for large files / OCR
                },
            );
            setResult(response.data);
        } catch (err) {
            const message =
                err.response?.data?.error
                || err.message
                || 'Upload failed. Is the backend running?';
            setError(message);
        } finally {
            setLoading(false);
        }
    }, [file]);

    const fileInfo = useMemo(() => {
        if (!file) return null;
        return `${file.name} (${formatFileSize(file.size)})`;
    }, [file]);

    return (
        <Container maxWidth="md" sx={{ py: 4 }}>
            <Typography
                variant="h3"
                component="h1"
                gutterBottom
                align="center"
                fontWeight="bold"
            >
                Document Analyzer
            </Typography>

            {/* Upload Section */}
            <Paper elevation={3} sx={{ p: 4, mb: 4, textAlign: 'center' }}>
                <input
                    accept={ACCEPTED_FILE_TYPES}
                    style={{ display: 'none' }}
                    id="file-upload-input"
                    type="file"
                    onChange={handleFileChange}
                />
                <label htmlFor="file-upload-input">
                    <Button
                        variant="outlined"
                        component="span"
                        startIcon={<CloudUploadIcon />}
                        sx={{ mb: 2 }}
                    >
                        Select Document
                    </Button>
                </label>

                {fileInfo && (
                    <Typography variant="body1" sx={{ mt: 1, mb: 2 }}>
                        Selected: <strong>{fileInfo}</strong>
                    </Typography>
                )}

                <Box sx={{ mt: 2 }}>
                    <Button
                        variant="contained"
                        color="primary"
                        onClick={handleUpload}
                        disabled={!file || loading}
                        size="large"
                    >
                        {loading ? (
                            <CircularProgress size={24} color="inherit" />
                        ) : (
                            'Analyze Document'
                        )}
                    </Button>
                </Box>
            </Paper>

            {/* Error Display */}
            {error && (
                <Alert severity="error" sx={{ mb: 4 }}>
                    {error}
                </Alert>
            )}

            {/* Results Display */}
            {result && <ResultDisplay result={result} />}
        </Container>
    );
}

export default App;
