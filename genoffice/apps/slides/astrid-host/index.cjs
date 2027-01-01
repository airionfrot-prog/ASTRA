try {
 require('../out/main/astrid.js')
} catch (error) {
 process.stderr.write(String(error.stack || error) + '\n')
 process.exit(1)
}
