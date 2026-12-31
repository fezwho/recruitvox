import { configure } from '@testing-library/react'

// Pages load when they are opened, which takes longer than the usual second on a busy computer.
configure({ asyncUtilTimeout: 5000 })
